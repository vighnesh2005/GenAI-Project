"""Step 0d: live judge check with the real judge model (skipped if Ollama / the model is unavailable).

3 known-correct answers (the ground truth itself) and 3 known-wrong answers (the ground truth of a
different question of the same type) from the v1 HistoryQA eval set. The verdicts must be
[1, 1, 1, 0, 0, 0] and every reply must parse via parse_judge_verdict. Uses a temp LLM cache so
data/llm_cache.sqlite is not touched.

Run: python -m tests.test_judge_live [--model qwen3:14b]
"""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

import requests

from src.config import BENCHMARK_DIR, RANDOM_SEED
from src.eval.run_experiments import load_jsonl
from src.eval.run_llm_eval import judge_with_llm_detail
from src.llm import CachedLLMClient


def build_cases():
    by = {}
    for q in load_jsonl(BENCHMARK_DIR / "historyqa_eval.jsonl"):
        by.setdefault(q["type"], []).append(q)
    types = ("param_added_commit", "why_changed", "version_at_commit")
    correct = [(by[t][0], str(by[t][0]["gt_answer"]), 1.0) for t in types]
    wrong = [(by[t][0], str(by[t][1]["gt_answer"]), 0.0) for t in types]
    return correct + wrong


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen3:14b")
    args = ap.parse_args()
    try:
        names = {m["name"] for m in requests.get("http://localhost:11434/api/tags", timeout=5).json()["models"]}
    except Exception as exc:
        print(f"[SKIP] Ollama not reachable: {exc}")
        return
    if args.model not in names:
        print(f"[SKIP] judge model {args.model} not installed")
        return
    with tempfile.TemporaryDirectory() as td:
        judge = CachedLLMClient(provider="ollama", model=args.model, cache_path=Path(td) / "c.sqlite", temperature=0.0, seed=RANDOM_SEED)
        for q, ans, want in build_cases():
            score, parsed, raw = judge_with_llm_detail(judge, q, ans)
            assert parsed, f"unparsable judge reply: {raw!r}"
            assert score == want, f"{q['qid']} ({q['type']}): expected {want}, got {score}; reply {raw!r}"
            print(f"    {q['qid']} {q['type']:18s} expected={want} got={score} reply={raw.strip()[:40]!r}")
    print(f"[PASS] test_judge_live ({args.model}): 3 correct accepted, 3 wrong rejected, all replies parsed")


if __name__ == "__main__":
    main()
