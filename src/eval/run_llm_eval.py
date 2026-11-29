"""End-to-end LLM answer generation & LLM-as-judge evaluation using CachedLLMClient."""

from __future__ import annotations

import argparse
import json
import re
import time
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from src.config import FREE_FALLBACK_MODELS, INDEX_DIR, RANDOM_SEED, RESULTS_DIR, ensure_dirs
from src.eval.baselines import FullFileGrepBaseline
from src.eval.run_experiments import bootstrap_ci, load_jsonl
from src.graph.graph_retriever import ChronoGraphRetriever
from src.indexer.ast_chunker import normalize_code
from src.indexer.git_indexer import tokenize_code
from src.llm import CachedLLMClient
from src.eval.raw_results import RawWriter, read_raw
from src.retriever.search import VersionRAGRetriever
from src.runtime_env import runtime_env

ANSWER_SYSTEM_PROMPT = (
    "You are a precise code repository assistant. Answer strictly using ONLY the retrieved Context below. "
    "Follow the required output format cleanly with no filler preamble. "
    "If the Context does not contain the requested commit, diff, or symbol version, output strictly: INSUFFICIENT_CONTEXT"
)

JUDGE_SYSTEM_PROMPT = (
    "You are a strict technical evaluator. Compare Candidate Answer against Ground Truth. "
    "Respond ONLY with JSON: {\"correct\": true} or {\"correct\": false}."
)


def format_hint_for_question(question: str) -> str:
    """Infer expected answer shape strictly from the user question text (identical across all retrievers)."""
    ql = question.lower().strip()
    if ql.startswith("which commit") or "first add" in ql or "first added" in ql:
        return "Output format: ONLY the exact 8-character commit SHA from Context (or INSUFFICIENT_CONTEXT)."
    if "look like" in ql or "implementation" in ql:
        return "Output format: the exact Python function/method code block from that version in Context (or INSUFFICIENT_CONTEXT)."
    if "what changed" in ql or "diff" in ql:
        return "Output format: quote the exact changed code lines (- old / + new) from the diff and a 1-line summary (or INSUFFICIENT_CONTEXT)."
    if ql.startswith("why ") or "why was" in ql:
        return "Output format: the exact commit reason / commit message explaining why the change was made (or INSUFFICIENT_CONTEXT)."
    return "Output format: concise factual answer from Context (or INSUFFICIENT_CONTEXT)."


QTYPES = ("version_at_commit", "param_added_commit", "version_diff", "why_changed")

# Judge candidates per provider; the first one that differs from the answerer is the default judge.
JUDGE_CANDIDATES = {
    "ollama": ["qwen3:4b", "gemma3:4b", "gemma4:e4b", "qwen2.5-coder:3b"],
    "opencode": list(FREE_FALLBACK_MODELS),
    "anthropic": ["claude-sonnet-5-5", "claude-haiku-5-5"],
}

DEFAULT_SYSTEMS = ["full_file_grep", "dense_snapshot", "versionrag_flat", "chronographrag"]


def default_judge_model(provider: str, answerer: str) -> str:
    for cand in JUDGE_CANDIDATES.get(provider, []):
        if cand != answerer:
            return cand
    raise ValueError(f"No default judge for provider {provider!r} that differs from answerer {answerer!r}; pass --judge-model")


def resolve_judge(provider: str, answerer: str, judge_model: str | None, allow_same_judge: bool = False) -> str:
    """Judge defaults to a model DIFFERENT from the answerer (self-judging inflates scores)."""
    judge = judge_model or default_judge_model(provider, answerer)
    if judge == answerer and not allow_same_judge:
        raise ValueError(f"Judge model {judge!r} equals the answerer; pass --allow-same-judge to do this deliberately")
    return judge


def stratified_subset(rows: List[Dict[str, object]], per_type: int = 10) -> List[Dict[str, object]]:
    """First `per_type` questions of each HistoryQA type (per_type=10 -> N=40). Raises if a type has fewer."""
    if per_type < 1:
        raise ValueError("per_type must be >= 1")
    by_t: Dict[str, List[Dict[str, object]]] = defaultdict(list)
    for r in rows:
        by_t[str(r["type"])].append(r)
    short = {qt: len(by_t[qt]) for qt in QTYPES if len(by_t[qt]) < per_type}
    if short:
        raise ValueError(f"per_type={per_type} exceeds available questions per type: {short}")
    out: List[Dict[str, object]] = []
    for qt in QTYPES:
        out.extend(by_t[qt][:per_type])
    return out


def _is_refusal(low: str) -> bool:
    refusal_cues = (
        "insufficient_context",
        "does not contain",
        "do not contain",
        "not contain the",
        "no information about",
        "not provided in the context",
        "cannot determine",
        "cannot answer",
        "only shows",
        "only provides",
    )
    return any(cue in low for cue in refusal_cues)


def deterministic_llm_answer_score(q: Dict[str, object], answer: str) -> float:
    low = answer.strip().lower()
    if not low or _is_refusal(low):
        return 0.0
    qtype = str(q["type"])
    if qtype == "param_added_commit":
        sha7 = str(q["gt_commit"])[:7].lower()
        return 1.0 if sha7 in low else 0.0
    if qtype == "version_at_commit":
        gt_toks = set(tokenize_code(normalize_code(str(q["gt_text"]))))
        ans_toks = set(tokenize_code(normalize_code(answer)))
        if not gt_toks:
            return 0.0
        return 1.0 if (len(gt_toks & ans_toks) / len(gt_toks)) >= 0.65 else 0.0
    if qtype == "version_diff":
        gt_lines = [
            ln[1:].strip()
            for ln in str(q.get("gt_diff", "")).splitlines()
            if (ln.startswith("+") or ln.startswith("-"))
            and not ln.startswith("+++")
            and not ln.startswith("---")
            and len(ln[1:].strip()) >= 4
        ]
        if not gt_lines:
            return 0.0
        hits = sum(1 for ln in gt_lines if ln.lower() in low)
        return 1.0 if (hits / len(gt_lines)) >= 0.40 else 0.0
    if qtype == "why_changed":
        msg_toks = {t for t in tokenize_code(str(q["gt_message"])) if len(t) > 2}
        ans_toks = set(tokenize_code(answer))
        return 1.0 if (msg_toks and len(msg_toks & ans_toks) / len(msg_toks) >= 0.50) else 0.0
    return 0.0


_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.IGNORECASE | re.DOTALL)
_FENCE_RE = re.compile(r"```(?:json)?", re.IGNORECASE)
_VERDICT_RE = re.compile(r'"correct"\s*:\s*"?(true|false)"?', re.IGNORECASE)


def _as_bool(val: object) -> Optional[bool]:
    if isinstance(val, bool):
        return val
    if isinstance(val, str) and val.strip().lower() in ("true", "false"):
        return val.strip().lower() == "true"
    return None


def parse_judge_verdict(text: str) -> Optional[bool]:
    """Parse a judge reply into True/False, or None if no verdict can be found.

    Robust to reasoning models: <think>...</think> blocks are removed (an unterminated <think> drops
    everything after it), markdown fences are ignored, and when several verdicts appear the LAST one
    wins. String booleans ("false") are parsed as booleans, never via bool("false") == True.
    """
    t = _THINK_BLOCK_RE.sub("", text or "")
    low = t.lower()
    if "<think>" in low:  # reasoning never closed: no final answer after it
        t = t[: low.index("<think>")]
    t = _FENCE_RE.sub("", t).strip()
    try:
        parsed = json.loads(t)
        if isinstance(parsed, dict) and "correct" in parsed:
            return _as_bool(parsed["correct"])
    except Exception:
        pass
    verdict: Optional[bool] = None
    for m in re.finditer(r"\{[^{}]*\}", t):
        try:
            obj = json.loads(m.group(0))
        except Exception:
            continue
        if isinstance(obj, dict) and "correct" in obj and _as_bool(obj["correct"]) is not None:
            verdict = _as_bool(obj["correct"])
    if verdict is not None:
        return verdict
    hits = _VERDICT_RE.findall(t)
    return hits[-1].lower() == "true" if hits else None


def judge_with_llm(llm: CachedLLMClient, q: Dict[str, object], answer: str) -> float:
    return judge_with_llm_detail(llm, q, answer)[0]


def judge_with_llm_detail(llm: CachedLLMClient, q: Dict[str, object], answer: str) -> Tuple[float, bool, str]:
    """(score, verdict_parsed, raw judge text). Empty/refusal answers score 0 without calling the judge."""
    low = answer.strip().lower()
    if not low or _is_refusal(low):
        return 0.0, True, "<not judged: empty or refusal>"
    gt_ref = str(q.get("gt_answer", ""))[:1200]
    prompt = (
        f"Question: {q['question']}\n"
        f"Question Type: {q['type']}\n"
        f"Ground Truth: {gt_ref}\n"
        f"Candidate Answer: {answer[:1200]}\n"
        "Return JSON {\"correct\": true} if the candidate answer provides the correct code/commit/diff/reason, else {\"correct\": false}."
    )
    resp = llm.complete(prompt=prompt, system=JUDGE_SYSTEM_PROMPT, max_tokens=40, json_mode=True)
    verdict = parse_judge_verdict(resp.text)
    return (1.0 if verdict else 0.0), verdict is not None, resp.text


def run_llm_eval(
    provider: str = "ollama",
    model: str = "qwen3:4b",
    judge_model: str | None = None,
    per_type: int = 5,
    budget: int = 2000,
    eval_sys: List[str] | None = None,
    out_stem: str = "llm_eval",
    judge_provider: str | None = None,
    temperature: float = 0.0,
    seed: int | None = RANDOM_SEED,
    allow_same_judge: bool = False,
    limit: int | None = None,
    out_dir: Path = RESULTS_DIR,
) -> Dict[str, object]:
    ensure_dirs()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    j_provider = judge_provider or provider
    j_model = resolve_judge(j_provider, model, judge_model, allow_same_judge)
    hqa = load_jsonl(INDEX_DIR.parent / "benchmarks" / "historyqa_eval.jsonl")
    subset = stratified_subset(hqa, per_type=per_type)
    if limit:
        subset = subset[:limit]
    chrono = ChronoGraphRetriever(index_dir=INDEX_DIR, use_cache=False, use_dual_state=False)
    shared_emb = chrono._get_embedder()
    full_file = FullFileGrepBaseline(index_dir=INDEX_DIR)
    dense_head = VersionRAGRetriever(
        index_dir=INDEX_DIR,
        use_router=False,
        use_lineage=False,
        retrieval_mode="dense",
        shared_embedder=shared_emb,
    )
    vrag_flat = VersionRAGRetriever(
        index_dir=INDEX_DIR,
        use_router=True,
        use_lineage=True,
        retrieval_mode="hybrid",
        shared_embedder=shared_emb,
    )
    systems = {
        "full_file_grep": lambda q, b, r: full_file.search(q, budget=b, repo=r).to_dict(),
        "dense_snapshot": lambda q, b, r: dense_head.search(q, budget=b, mode="CURRENT", repo=r).to_dict(),
        # same configuration and call as versionrag_flat in run_chronograph_eval's HistoryQA / SHA-free parts
        "versionrag_flat": lambda q, b, r: vrag_flat.search(q, budget=b, repo=r).to_dict(),
        "chronographrag": lambda q, b, r: chrono.search(q, budget=b, repo=r, state="committed").to_dict(),
    }
    if eval_sys is None:
        eval_sys = list(DEFAULT_SYSTEMS)
    unknown = [s for s in eval_sys if s not in systems]
    if unknown:
        raise ValueError(f"Unknown systems {unknown}; choose from {list(systems)}")

    llm = CachedLLMClient(provider=provider, model=model, temperature=temperature, seed=seed)
    judge_llm = CachedLLMClient(provider=j_provider, model=j_model, temperature=temperature, seed=seed)
    raw_path = out_dir / f"{out_stem}_raw.jsonl"
    summary: Dict[str, object] = {
        "provider": provider,
        "model": model,
        "judge_model": j_model,
        "answerer": {"provider": provider, "model": model},
        "judge": {"provider": j_provider, "model": j_model, "same_as_answerer": (j_provider, j_model) == (provider, model)},
        "temperature": temperature,
        "seed": seed,
        "per_type": per_type,
        "budget": budget,
        "n_questions": len(subset),
        "qids": [q["qid"] for q in subset],
        "systems_evaluated": list(eval_sys),
        "systems": {},
    }

    # Phase A: every answer first, then Phase B: every judgement. Same prompts and deterministic calls
    # as interleaving them, but the answerer and judge models are not swapped in/out of VRAM per question
    # (gemma4:e4b + qwen3:14b do not fit together on a 16 GB GPU: ~3.5 s per swap).
    answers: List[Dict[str, object]] = []
    for sys_name in eval_sys:
        fn = systems[sys_name]
        for idx, q in enumerate(subset, start=1):
            resp = fn(str(q["question"]), budget, str(q["repo"]))
            ctx = str(resp.get("context_text", ""))[:14000]
            fmt_hint = format_hint_for_question(str(q["question"]))
            ans_prompt = f"Context:\n{ctx}\n\nQuestion: {q['question']}\n{fmt_hint}\nDirect answer:"
            llm_resp = llm.complete(prompt=ans_prompt, system=ANSWER_SYSTEM_PROMPT, max_tokens=500, json_mode=False)
            answers.append({"sys_name": sys_name, "q": q, "resp": resp, "llm_resp": llm_resp})
            if idx % 10 == 0:
                print(f"  [answer {sys_name}] {idx}/{len(subset)}", flush=True)

    with RawWriter(raw_path) as raw:
        for a in answers:
            q, resp, llm_resp, sys_name = a["q"], a["resp"], a["llm_resp"], a["sys_name"]
            ans_text = llm_resp.text.strip()  # type: ignore[union-attr]
            judge_ok, judge_parsed, judge_raw = judge_with_llm_detail(judge_llm, q, ans_text)  # type: ignore[arg-type]
            raw.write(
                {
                    "qid": q["qid"],  # type: ignore[index]
                    "type": q["type"],  # type: ignore[index]
                    "repo": q["repo"],  # type: ignore[index]
                    "system": sys_name,
                    "budget": budget,
                    "answerer": model,
                    "judge": j_model,
                    "tokens_sent": resp.get("tokens_used", 0),  # type: ignore[union-attr]
                    "llm_tokens_in": llm_resp.tokens_in,  # type: ignore[union-attr]
                    "llm_tokens_out": llm_resp.tokens_out,  # type: ignore[union-attr]
                    "det_correct": deterministic_llm_answer_score(q, ans_text),  # type: ignore[arg-type]
                    "judge_correct": judge_ok,
                    "judge_parsed": judge_parsed,
                    "judge_raw": judge_raw[:200],
                    "answer_preview": ans_text[:250],
                }
            )

    rows_all = read_raw(raw_path)  # summary is computed from the raw file
    for sys_name in eval_sys:
        rows = [r for r in rows_all if r["system"] == sys_name]
        summary["systems"][sys_name] = {
            "n": len(rows),
            "det_correct": bootstrap_ci([r["det_correct"] for r in rows]),
            "judge_correct": bootstrap_ci([r["judge_correct"] for r in rows]),
            "judge_unparsed": sum(1 for r in rows if not r["judge_parsed"]),
            "judge_det_agreement": round(sum(1 for r in rows if r["det_correct"] == r["judge_correct"]) / max(1, len(rows)), 4),
            "tokens_sent": bootstrap_ci([float(r["tokens_sent"]) for r in rows]),
        }
        print(f"[LLM Eval DONE] {sys_name}: {summary['systems'][sys_name]}", flush=True)

    summary["elapsed_sec"] = round(time.perf_counter() - t0, 2)
    summary["environment"] = runtime_env()
    (out_dir / f"{out_stem}_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run end-to-end LLM evaluation")
    parser.add_argument("--provider", default="ollama")
    parser.add_argument("--model", default="qwen3:4b")
    parser.add_argument("--judge-model", default=None, help="Default: first JUDGE_CANDIDATES model that differs from --model")
    parser.add_argument("--judge-provider", default=None, help="Default: same as --provider")
    parser.add_argument("--allow-same-judge", action="store_true", help="Permit judge == answerer (not recommended)")
    parser.add_argument("--per-type", type=int, default=5, help="Questions per HistoryQA type (10 -> N=40)")
    parser.add_argument("--budget", type=int, default=2000)
    parser.add_argument("--systems", nargs="+", default=list(DEFAULT_SYSTEMS))
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--seed", type=int, default=RANDOM_SEED)
    parser.add_argument("--limit", type=int, default=None, help="Use only the first N questions (sanity runs)")
    parser.add_argument("--out-dir", type=Path, default=RESULTS_DIR)
    parser.add_argument("--out-stem", default="llm_eval")
    args = parser.parse_args()
    res = run_llm_eval(
        provider=args.provider,
        model=args.model,
        judge_model=args.judge_model,
        per_type=args.per_type,
        budget=args.budget,
        eval_sys=args.systems,
        out_stem=args.out_stem,
        judge_provider=args.judge_provider,
        temperature=args.temperature,
        seed=args.seed,
        allow_same_judge=args.allow_same_judge,
        limit=args.limit,
        out_dir=args.out_dir,
    )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
