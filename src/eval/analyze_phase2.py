"""Paired statistics for the Phase-2 report, computed only from raw result files.

For each comparison, rows are paired by question id and a paired bootstrap (1,000 resamples,
RANDOM_SEED) gives the 95% CI of the mean difference A - B. Writes results/phase2_analysis.json.

Run: python -m src.eval.analyze_phase2
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Dict, List

import numpy as np

from src.config import RANDOM_SEED, RESULTS_DIR
from src.eval.raw_results import read_raw

GRAPH_ABLATIONS = ["chrono_no_deps", "chrono_no_temporal", "chrono_no_hier"]
LLM_STEMS = {"qwen3:4b": "llm_eval_qwen3_4b", "gemma3:4b": "llm_eval_gemma3_4b", "qwen2.5-coder:3b": "llm_eval_qwen25coder3b", "gemma4:e4b": "llm_eval_gemma4_e4b"}


def paired(rows: List[Dict], a: str, b: str, metric: str, budget: int, n_boot: int = 1000) -> Dict[str, float]:
    by = defaultdict(dict)
    for r in rows:
        if int(r["budget"]) == budget and r["system"] in (a, b):
            by[r["qid"]][r["system"]] = float(r[metric])
    qids = sorted(q for q, d in by.items() if a in d and b in d)
    d = np.array([by[q][a] - by[q][b] for q in qids])
    rng = np.random.default_rng(RANDOM_SEED)
    boots = d[rng.integers(0, len(d), size=(n_boot, len(d)))].mean(axis=1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return {
        "a": a, "b": b, "metric": metric, "budget": budget, "n": len(qids),
        "mean_a": round(float(np.mean([by[q][a] for q in qids])), 4), "mean_b": round(float(np.mean([by[q][b] for q in qids])), 4),
        "diff": round(float(d.mean()), 4), "ci_low": round(float(lo), 4), "ci_high": round(float(hi), 4),
        "a_wins": int((d > 0).sum()), "b_wins": int((d < 0).sum()), "ties": int((d == 0).sum()),
        "significant": bool(lo > 0 or hi < 0),
    }


def main(results_dir: Path = RESULTS_DIR) -> Dict[str, object]:
    out: Dict[str, object] = {"method": "paired bootstrap over question ids, 1000 resamples, seed %d; diff = A - B" % RANDOM_SEED}
    for setting in ("asof_answerable", "leaky_answerable"):
        loc = read_raw(results_dir / f"chronograph_localization_raw_{setting}.jsonl")
        loc += [r for r in read_raw(results_dir / f"localization_raw_{setting}.jsonl") if r["system"] == "versionrag"]
        cpl = read_raw(results_dir / f"chronograph_coupling_raw_{setting}.jsonl")
        out[f"localization_{setting}"] = [paired(loc, "chronographrag", x, "sym_recall", 2000) for x in GRAPH_ABLATIONS + ["versionrag", "chrono_flat_graph", "chrono_msmarco"]]
        out[f"coupling_{setting}"] = [paired(cpl, "chronographrag", x, "cluster_recall", 2000) for x in GRAPH_ABLATIONS + ["versionrag_flat", "chrono_flat_graph", "chrono_msmarco"]]
        out[f"coupling_fullhit_{setting}"] = [paired(cpl, "chronographrag", x, "full_cluster_hit", 2000) for x in GRAPH_ABLATIONS + ["versionrag_flat"]]
    # leaky vs as-of for the same system and question: pair across files
    for name, files, metric in (
        ("localization", ("chronograph_localization_raw_asof_answerable.jsonl", "chronograph_localization_raw_leaky_answerable.jsonl"), "sym_recall"),
        ("coupling", ("chronograph_coupling_raw_asof_answerable.jsonl", "chronograph_coupling_raw_leaky_answerable.jsonl"), "cluster_recall"),
    ):
        asof, leaky = read_raw(results_dir / files[0]), read_raw(results_dir / files[1])
        res = []
        for s in sorted({r["system"] for r in asof}):
            rows = [dict(r, system="asof") for r in asof if r["system"] == s] + [dict(r, system="leaky") for r in leaky if r["system"] == s]
            res.append({"system": s, **paired(rows, "asof", "leaky", metric, 2000)})
        out[f"asof_minus_leaky_{name}"] = res
    llm = {}
    for model, stem in LLM_STEMS.items():
        p = results_dir / f"{stem}_raw.jsonl"
        if not p.exists():
            continue
        rows = read_raw(p)
        llm[model] = {
            "chrono_vs_versionrag_det": paired(rows, "chronographrag", "versionrag_flat", "det_correct", 2000),
            "chrono_vs_versionrag_judge": paired(rows, "chronographrag", "versionrag_flat", "judge_correct", 2000),
            "judge_det_agreement_all": round(sum(r["det_correct"] == r["judge_correct"] for r in rows) / len(rows), 4),
            "judge_det_agreement_rag_systems": round(sum(r["det_correct"] == r["judge_correct"] for r in rows if r["system"] in ("chronographrag", "versionrag_flat")) / max(1, sum(r["system"] in ("chronographrag", "versionrag_flat") for r in rows)), 4),
            "det_pass_judge_fail": sum(r["det_correct"] == 1 and r["judge_correct"] == 0 for r in rows),
            "det_fail_judge_pass": sum(r["det_correct"] == 0 and r["judge_correct"] == 1 for r in rows),
            "refusals": sum("insufficient_context" in str(r["answer_preview"]).lower() for r in rows),
            "judge_unparsed": sum(not r["judge_parsed"] for r in rows),
            "n_rows": len(rows),
        }
    out["llm"] = llm
    (results_dir / "phase2_analysis.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    res = main()
    for k, v in res.items():
        if isinstance(v, list):
            print(f"== {k}")
            for c in v:
                print(f"   {c.get('system', '')} {c['a']} - {c['b']} [{c['metric']} n={c['n']}]: {c['diff']*100:+.1f} pp [{c['ci_low']*100:+.1f}, {c['ci_high']*100:+.1f}] wins {c['a_wins']}/{c['b_wins']}/{c['ties']}{'  *' if c['significant'] else ''}")
    for m, d in res["llm"].items():
        a, j = d["chrono_vs_versionrag_det"], d["chrono_vs_versionrag_judge"]
        print(f"== llm {m}: det diff {a['diff']*100:+.1f} [{a['ci_low']*100:+.1f},{a['ci_high']*100:+.1f}]{'*' if a['significant'] else ''}  judge diff {j['diff']*100:+.1f} [{j['ci_low']*100:+.1f},{j['ci_high']*100:+.1f}]{'*' if j['significant'] else ''}  agree all {d['judge_det_agreement_all']} rag {d['judge_det_agreement_rag_systems']}  det+/judge- {d['det_pass_judge_fail']} det-/judge+ {d['det_fail_judge_pass']} refusals {d['refusals']}/{d['n_rows']}")
