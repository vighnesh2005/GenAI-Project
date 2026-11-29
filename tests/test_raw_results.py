"""Fix 3: per-question raw files, summaries computed from them.

Unit part (always): RawWriter/read_raw round-trip and summarize_by_system_budget == bootstrap_ci.
Verify part: `python -m tests.test_raw_results --verify <chronograph_summary*.json> [<nosha_summary.json>]`
recomputes every summary block from the raw files the summary names and checks: identical numbers,
one row per (question, system, budget), n == number of questions.

Run: python -m tests.test_raw_results [--verify ...]
"""

from __future__ import annotations

import argparse
import json
import tempfile
from collections import Counter
from pathlib import Path

from src.eval.raw_results import RawWriter, ci_block, read_raw, summarize_by_system_budget
from src.eval.run_experiments import bootstrap_ci


def test_roundtrip_and_summary() -> None:
    rows = [{"qid": f"q{i}", "system": s, "budget": b, "m": float((i * 7 + b) % 3 == 0)} for s in ("a", "b") for b in (500, 2000) for i in range(9)]
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "x_raw.jsonl"
        with RawWriter(p) as w:
            for r in rows:
                w.write(r)
        back = read_raw(p)
    assert back == rows
    summ = summarize_by_system_budget(back, ["m"])
    for s in ("a", "b"):
        for b in (500, 2000):
            vals = [r["m"] for r in rows if r["system"] == s and r["budget"] == b]
            assert summ[s][str(b)] == {"n": 9, "m": bootstrap_ci(vals)}
    assert ci_block([], ["m"]) == {"n": 0, "m": bootstrap_ci([])}


def _close(a: object, b: object) -> bool:
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def verify_chronograph(summary_path: Path) -> None:
    from src.eval.run_chronograph_eval import CPL_METRICS, HQA_METRICS, LOC_METRICS, NOSHA_METRICS

    from src.eval.run_chronograph_eval import REQUIRED_ABLATIONS

    summ = json.loads(Path(summary_path).read_text())
    for section in ("localization", "coupling"):
        if section in summ["raw_files"]:
            missing = [a for a in REQUIRED_ABLATIONS if a not in summ[section]]
            assert not missing, f"{section}: ablations {missing} not reported"
            budgets = {b for by_b in summ[section].values() for b in by_b}
            for a in REQUIRED_ABLATIONS:
                assert set(summ[section][a]) == budgets, f"{section}/{a}: not run at every budget"
            print(f"    {section}: ablations {list(REQUIRED_ABLATIONS)} reported at budgets {sorted(budgets, key=int)}")
    metrics = {"historyqa": HQA_METRICS, "nosha": NOSHA_METRICS, "localization": LOC_METRICS, "coupling": CPL_METRICS}
    key = {"historyqa": "historyqa", "nosha": "nosha_2k", "localization": "localization", "coupling": "coupling"}
    for section, raw_file in summ["raw_files"].items():
        rows = read_raw(Path(raw_file))
        dup = [k for k, c in Counter((r["qid"], r["system"], r["budget"], r.get("turn")) for r in rows).items() if c > 1]
        assert not dup, f"{section}: duplicate rows {dup[:3]}"
        if section == "hot_cache":
            assert len(rows) == 3 * summ["hot_cache"]["n_queries"]
            continue
        recomputed = summarize_by_system_budget(rows, metrics[section])
        if section == "nosha":
            recomputed = {s: blk["2000"] for s, blk in recomputed.items()}
        assert _close(recomputed, summ[key[section]]), f"{section}: summary differs from raw recomputation"
        n_q = summ["n"][section]
        for s, by_b in (summ[key[section]].items() if section != "nosha" else [(s, {"2000": blk}) for s, blk in summ["nosha_2k"].items()]):
            for b, blk in by_b.items():
                assert blk["n"] == n_q, f"{section}/{s}@{b}: n={blk['n']} != {n_q} questions"
        print(f"    {section}: {len(rows)} raw rows, {len(recomputed)} systems, summary == raw recomputation, n={n_q}")


def verify_nosha(summary_path: Path) -> None:
    summ = json.loads(Path(summary_path).read_text())
    rows = read_raw(Path(summ["raw_file"]))
    recomputed = {s: blk["2000"] for s, blk in summarize_by_system_budget(rows, ("sym_recall", "exact_version", "answer_correct")).items()}
    assert _close(recomputed, summ["systems"]), "nosha summary differs from raw recomputation"
    assert all(blk["n"] == summ["n_questions"] for blk in summ["systems"].values())
    print(f"    nosha: {len(rows)} raw rows, summary == raw recomputation, n={summ['n_questions']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", nargs="*", type=Path, default=[])
    args = ap.parse_args()
    test_roundtrip_and_summary()
    print("[PASS] test_roundtrip_and_summary")
    for p in args.verify:
        (verify_nosha if "nosha" in p.name else verify_chronograph)(p)
        print(f"[PASS] verify {p.name}")
    print("[PASS] test_raw_results")


if __name__ == "__main__":
    main()
