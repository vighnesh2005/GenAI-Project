"""Evaluate ChronoGraphRAG, the Repo-Map baseline, graph and re-ranker ablations, coupling, and the hot cache."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import tempfile
import time
from collections import defaultdict
from pathlib import Path
from typing import Callable, Dict, List

from src.config import BENCHMARK_DIR, INDEX_DIR, RESULTS_DIR, TOKEN_BUDGETS, ensure_dirs
from src.eval.baselines import FullFileGrepBaseline
from src.eval.eval_settings import (
    add_eval_args,
    as_of_commit,
    audited,
    prepare_commit_questions,
    result_suffix,
    sections_tag,
)
from src.eval.repo_map_baseline import RepoMapBaseline
from src.eval.run_experiments import (
    _f1_score,
    bootstrap_ci,
    load_jsonl,
    score_historyqa_item,
    score_localization_item,
)
from src.eval.raw_results import RawWriter, ci_block, read_raw, summarize_by_system_budget
from src.eval.run_nosha_eval import strip_shas

HQA_METRICS = ("sym_recall", "sym_precision", "sym_f1", "mrr", "exact_version", "ver_precision", "ver_f1", "answer_correct", "tokens_used", "latency_ms")
NOSHA_METRICS = ("sym_recall", "sym_precision", "sym_f1", "exact_version", "ver_precision", "answer_correct")
LOC_METRICS = ("sym_recall", "sym_precision", "sym_f1", "mrr", "file_recall", "file_precision", "tokens_used")
# Graph ablations that must be reported for BOTH Localization and Coupling, in every setting.
REQUIRED_ABLATIONS = ("chrono_no_deps", "chrono_no_temporal", "chrono_no_hier")
CPL_METRICS = ("cluster_recall", "cluster_precision", "cluster_f1", "file_precision", "full_cluster_hit", "tokens_used", "gt_full_tokens", "token_savings_pct")
from src.graph.graph_retriever import ChronoGraphRetriever
from src.retriever.search import VersionRAGRetriever
from src.runtime_env import runtime_env


def score_coupling_item(q: Dict[str, object], resp_dict: Dict[str, object]) -> Dict[str, float]:
    items = resp_dict.get("items", [])
    gt_sids = set(q["gt_symbol_ids"])  # type: ignore[arg-type]
    gt_paths = set(q["gt_paths"])  # type: ignore[arg-type]
    matched = set()
    sym_hit_items = 0
    file_hit_items = 0
    for it in items:
        in_gt_path = it["path"] in gt_paths
        if in_gt_path:
            file_hit_items += 1
        it_matched = False
        if it["symbol_id"] in gt_sids:
            matched.add(it["symbol_id"])
            it_matched = True
        elif in_gt_path:
            for gs in gt_sids:
                short = gs.split("::")[-1].split(".")[-1]
                if short in str(it["text"]):
                    matched.add(gs)
                    it_matched = True
        if it_matched:
            sym_hit_items += 1
    cluster_recall = len(matched) / max(1, len(gt_sids))
    cluster_precision = (sym_hit_items / len(items)) if items else 0.0
    cluster_f1 = _f1_score(cluster_precision, cluster_recall)
    file_precision = (file_hit_items / len(items)) if items else 0.0
    full_hit = 1.0 if len(matched) == len(gt_sids) else 0.0
    tok_used = int(resp_dict.get("tokens_used", 0))
    gt_full = max(tok_used, int(q.get("gt_full_files_tokens", tok_used)))
    return {
        "cluster_recall": cluster_recall,
        "cluster_precision": cluster_precision,
        "cluster_f1": cluster_f1,
        "file_precision": file_precision,
        "full_cluster_hit": full_hit,
        "tokens_used": float(tok_used),
        "gt_full_tokens": float(gt_full),
        "token_savings_pct": max(0.0, (gt_full - tok_used) / max(1, gt_full)),
    }


CHRONO_SECTIONS = ("historyqa", "nosha", "localization", "coupling", "hot_cache")


def index_fingerprint(index_dir: Path) -> Dict[str, str]:
    """md5 of every file in an index directory (used to prove an eval section did not mutate it)."""
    out = {}
    for p in sorted(Path(index_dir).iterdir()):
        # -wal / -shm are SQLite's transient runtime files (created by any reader of a WAL database)
        if p.is_file() and not p.name.endswith(("-wal", "-shm")):
            h = hashlib.md5()
            with p.open("rb") as f:
                for blk in iter(lambda: f.read(1 << 20), b""):
                    h.update(blk)
            out[p.name] = h.hexdigest()
    return out


def scratch_index_copy(index_dir: Path, dest: Path) -> Path:
    """Copy versionrag.sqlite (the only file HotChunkCache writes) into dest; symlink the read-only rest."""
    dest.mkdir(parents=True, exist_ok=True)
    for p in Path(index_dir).iterdir():
        if not p.is_file() or p.name.startswith("versionrag.sqlite-"):
            continue
        if p.name == "versionrag.sqlite":
            shutil.copy2(p, dest / p.name)
        else:
            (dest / p.name).symlink_to(p.resolve())
    return dest


def main() -> None:
    parser = argparse.ArgumentParser(description="ChronoGraphRAG HistoryQA / SHA-free / Localization / Coupling / Hot-cache eval")
    add_eval_args(parser, CHRONO_SECTIONS)
    args = parser.parse_args()
    run(args.setting, args.questions, tuple(args.sections), args.limit, args.out_dir)


def run(setting: str, questions: str, sections: tuple, limit: int | None, out_dir: Path) -> Dict[str, object]:
    ensure_dirs()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()

    hqa = load_jsonl(BENCHMARK_DIR / "historyqa_eval.jsonl")
    loc = prepare_commit_questions(load_jsonl(BENCHMARK_DIR / "localization.jsonl"), INDEX_DIR, setting, questions, limit)
    cpl = prepare_commit_questions(load_jsonl(BENCHMARK_DIR / "coupling.jsonl"), INDEX_DIR, setting, questions, limit)

    by_t: Dict[str, List[Dict[str, object]]] = defaultdict(list)
    for r in hqa:
        by_t[str(r["type"])].append(r)
    nosha = [strip_shas(r) for qt in ("version_at_commit", "param_added_commit", "version_diff", "why_changed") for r in by_t[qt][:20]]
    if limit:
        hqa, nosha = hqa[:limit], nosha[:limit]

    # Load shared models once (ChronoGraphRAG defaults to Two-Stage Hier + 4D Graph, without English MS-MARCO)
    chrono = ChronoGraphRetriever(index_dir=INDEX_DIR, use_cache=False, use_dual_state=False)
    emb = chrono._get_embedder()
    rerank = chrono._get_reranker()

    full_file = FullFileGrepBaseline(index_dir=INDEX_DIR)
    repo_map = RepoMapBaseline(index_dir=INDEX_DIR)
    dense_head = VersionRAGRetriever(index_dir=INDEX_DIR, use_router=False, use_lineage=False, retrieval_mode="dense", shared_embedder=emb)
    vrag_flat = VersionRAGRetriever(index_dir=INDEX_DIR, use_router=True, use_lineage=True, retrieval_mode="hybrid", shared_embedder=emb)

    chrono_no_two_stage = ChronoGraphRetriever(index_dir=INDEX_DIR, use_reranker=False, use_two_stage_hier=False, use_cache=False, use_dual_state=False, shared_embedder=emb, shared_reranker=rerank)
    chrono_msmarco = ChronoGraphRetriever(index_dir=INDEX_DIR, use_reranker=True, use_two_stage_hier=True, use_cache=False, use_dual_state=False, shared_embedder=emb, shared_reranker=rerank)
    chrono_no_deps = ChronoGraphRetriever(index_dir=INDEX_DIR, use_dependency_edges=False, use_cache=False, use_dual_state=False, shared_embedder=emb, shared_reranker=rerank)
    chrono_no_temp = ChronoGraphRetriever(index_dir=INDEX_DIR, use_temporal_4d=False, use_cache=False, use_dual_state=False, shared_embedder=emb, shared_reranker=rerank)
    chrono_no_hier = ChronoGraphRetriever(index_dir=INDEX_DIR, use_hierarchical_pruning=False, use_two_stage_hier=False, use_cache=False, use_dual_state=False, shared_embedder=emb, shared_reranker=rerank)

    sfx = result_suffix(setting, questions)
    raw_paths = {
        "historyqa": out_dir / "chronograph_historyqa_raw.jsonl",
        "nosha": out_dir / "chronograph_nosha_raw.jsonl",
        "localization": out_dir / f"chronograph_localization_raw{sfx}.jsonl",
        "coupling": out_dir / f"chronograph_coupling_raw{sfx}.jsonl",
        "hot_cache": out_dir / "chronograph_hotcache_raw.jsonl",
    }
    summary: Dict[str, object] = {
        "sections": list(sections),
        "commit_setting": setting,
        "commit_questions": questions,
        "n": {"historyqa": len(hqa), "nosha": len(nosha), "localization": len(loc), "coupling": len(cpl)},
        # raw file names are relative to the summary's own directory (they are written next to it)
        "raw_files": {k: v.name for k, v in raw_paths.items() if k in sections},
        "historyqa": {},
        "historyqa_by_type_2k": {},
        "nosha_2k": {},
        "localization": {},
        "coupling": {},
        "hot_cache": {},
    }

    def commit_row(sc: Dict[str, object], q: Dict[str, object], sname: str, b: int) -> Dict[str, object]:
        sc.update(
            {
                "qid": q["qid"],
                "repo": q["repo"],
                "system": sname,
                "budget": b,
                "setting": setting,
                "n_gt": q["n_gt"],
                "n_gt_pre": q["n_gt_pre"],
                "answerable_asof": q["answerable_asof"],
            }
        )
        return sc

    # 1. HistoryQA across all 5 budgets for ChronoGraphRAG  (raw -> summary)
    if "historyqa" in sections:
        with RawWriter(raw_paths["historyqa"]) as raw:
            for b in TOKEN_BUDGETS:
                for q in hqa:
                    sc = score_historyqa_item(q, chrono.search(str(q["question"]), budget=b, repo=str(q["repo"]), state="committed").to_dict())
                    raw.write({**sc, "system": "chronographrag", "budget": b})
        rows = read_raw(raw_paths["historyqa"])
        summary["historyqa"] = summarize_by_system_budget(rows, HQA_METRICS)
        rows_2k = [r for r in rows if int(r["budget"]) == 2000]
        for qt in ("version_at_commit", "param_added_commit", "version_diff", "why_changed"):
            summary["historyqa_by_type_2k"][qt] = ci_block([r for r in rows_2k if r["type"] == qt], ("exact_version", "answer_correct", "mrr"))
        for b, blk in summary["historyqa"]["chronographrag"].items():
            print(f"[Chrono HQA @{b} n={blk['n']}] exact={blk['exact_version']['mean']:.3f} ans={blk['answer_correct']['mean']:.3f}", flush=True)

    # 2. SHA-Free @2k for ChronoGraphRAG & VersionRAG  (raw -> summary)
    if "nosha" in sections:
        nosha_systems = {
            "chronographrag": lambda q: chrono.search(str(q["question"]), budget=2000, repo=str(q["repo"]), state="committed").to_dict(),
            "versionrag_flat": lambda q: vrag_flat.search(str(q["question"]), budget=2000, repo=str(q["repo"])).to_dict(),
        }
        with RawWriter(raw_paths["nosha"]) as raw:
            for sname, fn in nosha_systems.items():
                for q in nosha:
                    raw.write({**score_historyqa_item(q, fn(q)), "system": sname, "budget": 2000, "question": q["question"]})
        by_sys = summarize_by_system_budget(read_raw(raw_paths["nosha"]), NOSHA_METRICS)
        summary["nosha_2k"] = {s: blk["2000"] for s, blk in by_sys.items()}
        print(f"[Chrono SHA-Free @2k] {summary['nosha_2k']['chronographrag']}", flush=True)

    # 3. Localization with clean Two-Stage Hier vs Flat-Graph vs MS-MARCO separation  (raw -> summary)
    if "localization" in sections:
        loc_systems: Dict[str, Callable[..., Dict[str, object]]] = {
            "repo_map_pagerank": lambda q, b, r, c=None: repo_map.search(q, budget=b, repo=r, as_of=c).to_dict(),
            "dense_snapshot": lambda q, b, r, c=None: dense_head.search(q, budget=b, mode="CURRENT", repo=r, as_of=c).to_dict(),
            "versionrag_flat": lambda q, b, r, c=None: vrag_flat.search(q, budget=b, mode="CURRENT", repo=r, as_of=c).to_dict(),
            "chrono_flat_graph": lambda q, b, r, c=None: chrono_no_two_stage.search(q, budget=b, mode="CURRENT", repo=r, state="committed", as_of=c).to_dict(),
            "chrono_msmarco": lambda q, b, r, c=None: chrono_msmarco.search(q, budget=b, mode="CURRENT", repo=r, state="committed", as_of=c).to_dict(),
            "chrono_no_deps": lambda q, b, r, c=None: chrono_no_deps.search(q, budget=b, mode="CURRENT", repo=r, state="committed", as_of=c).to_dict(),
            "chrono_no_temporal": lambda q, b, r, c=None: chrono_no_temp.search(q, budget=b, mode="CURRENT", repo=r, state="committed", as_of=c).to_dict(),
            "chrono_no_hier": lambda q, b, r, c=None: chrono_no_hier.search(q, budget=b, mode="CURRENT", repo=r, state="committed", as_of=c).to_dict(),
            "chronographrag": lambda q, b, r, c=None: chrono.search(q, budget=b, mode="CURRENT", repo=r, state="committed", as_of=c).to_dict(),
        }
        with RawWriter(raw_paths["localization"]) as raw:
            for sname, fn in loc_systems.items():
                for b in (500, 1000, 2000, 4000):
                    for q in loc:
                        resp = audited(fn(str(q["question"]), b, str(q["repo"]), as_of_commit(q, setting)), q, setting, INDEX_DIR, sname)
                        raw.write(commit_row(score_localization_item(q, resp), q, sname, b))
        summary["localization"] = summarize_by_system_budget(read_raw(raw_paths["localization"]), LOC_METRICS)
        for sname, by_b in summary["localization"].items():
            l2 = by_b["2000"]
            print(f"[Loc @2k {setting}/{questions} n={l2['n']}] {sname}: sym_rec={l2['sym_recall']['mean']:.3f} sym_prec={l2['sym_precision']['mean']:.3f} f1={l2['sym_f1']['mean']:.3f} mrr={l2['mrr']['mean']:.3f} file={l2['file_recall']['mean']:.3f}", flush=True)

    # 4. Multi-Function Agent Coupling Benchmark @ 2000 & 4000  (raw -> summary)
    if "coupling" in sections:
        cpl_systems: Dict[str, Callable[..., Dict[str, object]]] = {
            "full_file_grep": lambda q, b, r, c=None: full_file.search(q, budget=b, repo=r, as_of=c).to_dict(),
            "repo_map_pagerank": lambda q, b, r, c=None: repo_map.search(q, budget=b, repo=r, as_of=c).to_dict(),
            "dense_snapshot": lambda q, b, r, c=None: dense_head.search(q, budget=b, mode="CURRENT", repo=r, as_of=c).to_dict(),
            "versionrag_flat": lambda q, b, r, c=None: vrag_flat.search(q, budget=b, mode="CURRENT", repo=r, as_of=c).to_dict(),
            "chrono_flat_graph": lambda q, b, r, c=None: chrono_no_two_stage.search(q, budget=b, mode="CURRENT", repo=r, state="committed", as_of=c).to_dict(),
            "chrono_msmarco": lambda q, b, r, c=None: chrono_msmarco.search(q, budget=b, mode="CURRENT", repo=r, state="committed", as_of=c).to_dict(),
            "chrono_no_deps": lambda q, b, r, c=None: chrono_no_deps.search(q, budget=b, mode="CURRENT", repo=r, state="committed", as_of=c).to_dict(),
            "chrono_no_temporal": lambda q, b, r, c=None: chrono_no_temp.search(q, budget=b, mode="CURRENT", repo=r, state="committed", as_of=c).to_dict(),
            "chrono_no_hier": lambda q, b, r, c=None: chrono_no_hier.search(q, budget=b, mode="CURRENT", repo=r, state="committed", as_of=c).to_dict(),
            "chronographrag": lambda q, b, r, c=None: chrono.search(q, budget=b, mode="CURRENT", repo=r, state="committed", as_of=c).to_dict(),
        }
        with RawWriter(raw_paths["coupling"]) as raw:
            for sname, fn in cpl_systems.items():
                for b in (2000, 4000):
                    for q in cpl:
                        resp = audited(fn(str(q["question"]), b, str(q["repo"]), as_of_commit(q, setting)), q, setting, INDEX_DIR, sname)
                        raw.write(commit_row(score_coupling_item(q, resp), q, sname, b))
        summary["coupling"] = summarize_by_system_budget(read_raw(raw_paths["coupling"]), CPL_METRICS)
        for sname, by_b in summary["coupling"].items():
            c2 = by_b["2000"]
            print(f"[Coupling @2k {setting}/{questions} n={c2['n']}] {sname}: cluster_rec={c2['cluster_recall']['mean']:.3f} full_hit={c2['full_cluster_hit']['mean']:.3f} save={c2['token_savings_pct']['mean']*100:.1f}%", flush=True)

    # 5. Hot-Chunk Cache multi-turn agent latency benchmark (20 queries x 3 turns)  (raw -> summary)
    if "hot_cache" in sections:
        # HotChunkCache persists chunk_access_stats into versionrag.sqlite, so this section runs on a
        # temporary copy and data/index is verified md5-unchanged afterwards.
        before = index_fingerprint(INDEX_DIR)
        tmp_root = Path(tempfile.mkdtemp(prefix="hotcache_index_"))
        hot_index = scratch_index_copy(INDEX_DIR, tmp_root / "index")
        cached_chrono = ChronoGraphRetriever(index_dir=hot_index, use_cache=True, use_dual_state=True, shared_embedder=emb, shared_reranker=rerank)
        with RawWriter(raw_paths["hot_cache"]) as raw:
            for turn in range(3):  # turn 0 = cold, turns 1-2 = warm repeats of the same 20 queries
                for q in hqa[:20]:
                    r = cached_chrono.search(str(q["question"]), budget=2000, repo=str(q["repo"]))
                    raw.write(
                        {
                            "qid": q["qid"],
                            "system": "chronographrag_cached",
                            "budget": 2000,
                            "turn": turn,
                            "latency_ms": r.latency_ms,
                            "cache_hit": "cache_hit" in r.route_reason,
                            "tokens_used": r.tokens_used,
                        }
                    )
        rows = read_raw(raw_paths["hot_cache"])
        cold_lat = [float(r["latency_ms"]) for r in rows if int(r["turn"]) == 0]
        warm_lat = [float(r["latency_ms"]) for r in rows if int(r["turn"]) > 0]
        n_warm_turns = len({int(r["turn"]) for r in rows if int(r["turn"]) > 0}) or 1
        c_stats = cached_chrono.session_stats()["cache"]
        summary["hot_cache"] = {
            "n_queries": len(cold_lat),
            "cold_latency_ms": bootstrap_ci(cold_lat),
            "warm_latency_ms": bootstrap_ci(warm_lat),
            "speedup_x": round(sum(cold_lat) / max(0.01, sum(warm_lat) / float(n_warm_turns)), 2),
            "query_cache_hit_rate": round(sum(1 for r in rows if r["cache_hit"]) / max(1, len(rows)), 4),
            # Chunk/blob-level counters live inside the cache, not in per-query rows:
            "cache_internal_stats": c_stats,
            **c_stats,
        }
        cached_chrono.hot_cache.flush_stats()  # type: ignore[union-attr]
        del cached_chrono
        shutil.rmtree(tmp_root, ignore_errors=True)
        after = index_fingerprint(INDEX_DIR)
        if after != before:
            raise RuntimeError(f"hot_cache section mutated {INDEX_DIR}: {sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))}")
        summary["hot_cache"]["index_md5_unchanged"] = True
        print(f"[HotCache] cold={summary['hot_cache']['cold_latency_ms']['mean']:.1f}ms warm={summary['hot_cache']['warm_latency_ms']['mean']:.2f}ms hit_rate={c_stats['overall_hit_rate']}", flush=True)

    for section in ("localization", "coupling"):
        if section in sections:
            missing = [a for a in REQUIRED_ABLATIONS if a not in summary[section]]
            if missing:
                raise RuntimeError(f"{section} summary is missing required ablations {missing}")
    summary["ablations_reported"] = {s: list(REQUIRED_ABLATIONS) for s in ("localization", "coupling") if s in sections}

    summary["elapsed_sec"] = round(time.perf_counter() - t0, 2)
    summary["environment"] = runtime_env()
    out_path = out_dir / f"chronograph_summary{result_suffix(setting, questions)}{sections_tag(sections, CHRONO_SECTIONS)}.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Done in {summary['elapsed_sec']}s -> {out_path}")
    return summary


if __name__ == "__main__":
    main()
