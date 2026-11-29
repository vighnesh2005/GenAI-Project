"""Stress-test VersionRAG on HistoryQA queries with all commit SHAs stripped (SHA-free natural queries)."""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional

from src.config import BENCHMARK_DIR, INDEX_DIR, RESULTS_DIR, ensure_dirs
from src.eval.run_experiments import (
    bootstrap_ci,
    build_systems,
    load_jsonl,
    score_historyqa_item,
)
from src.eval.raw_results import RawWriter, read_raw, summarize_by_system_budget
from src.runtime_env import runtime_env


def strip_shas(q: Dict[str, object]) -> Dict[str, object]:
    out = dict(q)
    qt = str(q["type"])
    sym = str(q["symbol_name"])
    repo = str(q["repo"])
    path = str(q["path"])
    if qt == "version_at_commit":
        out["question"] = f"What did `{sym}` in {repo} ({path}) look like in its previous version?"
    elif qt == "version_diff":
        out["question"] = f"What changed in `{sym}` ({path}) in {repo} between recent versions?"
    elif qt == "why_changed":
        out["question"] = f"Why was `{sym}` in {repo} ({path}) changed in its recent modification?"
    else:
        # param_added_commit already has no SHA in prompt
        out["question"] = re.sub(r"\b[0-9a-f]{7,40}\b", "", str(q["question"]))
    return out


NOSHA_SYSTEMS = ["full_file_grep", "dense_snapshot", "bm25_only", "versionrag", "ablation_no_lineage"]


def main() -> None:
    parser = argparse.ArgumentParser(description="SHA-free HistoryQA stress test (N=80 @ 2k)")
    parser.add_argument("--limit", type=int, default=None, help="Use only the first N questions (sanity runs)")
    parser.add_argument("--out-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args()
    run(limit=args.limit, out_dir=args.out_dir)


def run(limit: Optional[int] = None, out_dir: Path = RESULTS_DIR) -> Dict[str, object]:
    ensure_dirs()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    hqa = load_jsonl(BENCHMARK_DIR / "historyqa_eval.jsonl")
    by_t: Dict[str, List[Dict[str, object]]] = defaultdict(list)
    for r in hqa:
        by_t[str(r["type"])].append(r)

    subset: List[Dict[str, object]] = []
    for qt in ("version_at_commit", "param_added_commit", "version_diff", "why_changed"):
        for r in by_t[qt][:20]:
            subset.append(strip_shas(r))
    subset = subset[:limit] if limit else subset

    systems = build_systems(INDEX_DIR, INDEX_DIR.parent / "index_no_ast")
    raw_path = out_dir / "nosha_raw.jsonl"
    with RawWriter(raw_path) as raw:
        for sys_name in NOSHA_SYSTEMS:
            fn = systems[sys_name]
            for q in subset:
                resp = fn(str(q["question"]), 2000, str(q["repo"]))
                raw.write({**score_historyqa_item(q, resp), "system": sys_name, "budget": 2000, "question": q["question"]})

    by_sys = summarize_by_system_budget(read_raw(raw_path), ("sym_recall", "exact_version", "answer_correct"))
    summary: Dict[str, object] = {"n_questions": len(subset), "budget": 2000, "raw_file": str(raw_path), "systems": {}}
    for sys_name in NOSHA_SYSTEMS:
        summary["systems"][sys_name] = by_sys[sys_name]["2000"]
        print(f"[SHA-Free @2k n={len(subset)}] {sys_name}: {summary['systems'][sys_name]}")

    summary["environment"] = runtime_env()
    (out_dir / "nosha_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    main()
