"""Write the README "Key Verified Results" block from report/numbers.json (the same macros as the report).

The block sits between the markers below in README.md and is replaced in place; the rest of the README is
left alone. Run src.eval.export_paper_numbers first. tests/test_report_numbers.py checks the block is fresh.

Usage: python -m src.eval.export_readme_results [--readme README.md] [--check]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from src.config import PROJECT_ROOT

BEGIN = "<!-- BEGIN GENERATED RESULTS (src/eval/export_readme_results.py; do not edit by hand) -->"
END = "<!-- END GENERATED RESULTS -->"


def plain(v: str) -> str:
    """LaTeX macro value -> markdown text."""
    v = v.replace("{,}", ",").replace("$+$", "+").replace("$-$", "−").replace("$\\pm$", "±")
    v = re.sub(r"\\texttt\{([^}]*)\}", r"`\1`", v)
    return v


def block(nums_path: Path) -> str:
    raw = json.loads(nums_path.read_text())
    N = {k: plain(d["value"]) for k, d in raw.items()}
    g = lambda k: N[k]  # noqa: E731  (KeyError if a macro disappears)
    lines = [
        BEGIN,
        "",
        f"All numbers below are generated from `results/` by `src/eval/export_paper_numbers.py` (same values and rounding as the report). "
        f"Main budget {g('BudgetMain')} tokens; 95% bootstrap CIs; \"paired\" = paired bootstrap by question ({g('NBootstrap')} resamples, seed {g('Seed')}), "
        f"from `results/phase2_analysis.json`. Hardware: NVIDIA {g('GPUName')} ({g('GPUVRAM')} GiB), {g('CPUName')}; `PYTHONHASHSEED=0`. "
        f"Commit-derived tasks use the leakage-free **as-of** setting on the answerable subset (see Corrections). Full tables: [`results/RESULTS.md`](results/RESULTS.md), report: [`report/main.pdf`](report/main.pdf).",
        "",
        "| Task (n) | ChronoGraphRAG | VersionRAG (flat) | Paired difference [95% CI] | Verdict |",
        "|---|---|---|---|---|",
        f"| HistoryQA exact-version (n={g('NHQA')}) | {g('HQAExactChrono')}% {g('HQAExactChronoCI')} | {g('HQAExactVrag')}% | — | ChronoGraphRAG ahead; snapshot baselines ≤ {g('HQAExactSnapMax')}% |",
        f"| HistoryQA answer in context (n={g('NHQA')}) | {g('HQAAnsChrono')}% | {g('HQAAnsVrag')}% | — | ChronoGraphRAG ahead |",
        f"| SHA-free exact-version (n={g('NNoSHA')}) | {g('NoSHAExactChrono')}% | {g('NoSHAExactVrag')}% | — | ChronoGraphRAG ahead |",
        f"| Coupling cluster recall, as-of (n={g('NCplAns')}) | {g('CplRecAsofChrono')}% | {g('CplRecAsofVrag')}% | {g('CplPairedDelta')} pp {g('CplPairedCI')} | ChronoGraphRAG significantly ahead |",
        f"| Coupling full-cluster hit, as-of (n={g('NCplAns')}) | {g('CplHitAsofChrono')}% | {g('CplHitAsofVrag')}% | {g('CplHitPairedDelta')} pp {g('CplHitPairedCI')} | borderline (CI touches 0) |",
        f"| Bug localization symbol recall, as-of (n={g('NLocAns')}) | {g('LocRecAsofChrono')}% | {g('LocRecAsofVrag')}% | {g('LocPairedDelta')} pp {g('LocPairedCI')} | **VersionRAG significantly ahead** |",
        f"| Bug localization MRR, as-of (n={g('NLocAns')}) | {g('LocMRRAsofChrono')} | {g('LocMRRAsofVrag')} | — | VersionRAG ahead |",
        f"| SWE-bench Lite file recall @{g('BudgetMain')} (n={g('NSWE')}) | {g('SWEFileChrono')}% | {g('SWEFileVrag')}% | — | tie with ChronoGraph (Flat Graph) {g('SWEFileFlat')}%; at {g('BudgetHigh')} tokens +MS-MARCO leads ({g('SWEFileMSMFourK')}% vs {g('SWEFileChronoFourK')}%) |",
        "",
        f"**Graph ablations** (as-of, paired; each value = full ChronoGraphRAG − ChronoGraphRAG without the component, so positive means the component helps):",
        f"- Temporal co-change edges (D4): {g('CplAblNoTemporalDelta')} pp coupling recall {g('CplAblNoTemporalCI')} (significant); {g('LocAblNoTemporalDelta')} pp localization (identical results on all {g('LocAblNoTemporalTies')} questions).",
        f"- Dependency edges (D3): {g('CplAblNoDepsDelta')} pp coupling {g('CplAblNoDepsCI')}, {g('LocAblNoDepsDelta')} pp localization {g('LocAblNoDepsCI')}; both n.s.",
        f"- Hierarchical pruning: {g('LocAblNoHierDelta')} pp localization {g('LocAblNoHierCI')}, i.e. the system does better without it.",
        "",
        f"**Leakage.** Moving from leaky to as-of changes ChronoGraphRAG localization by {g('LeakLocChronoDelta')} pp {g('LeakLocChronoCI')}. "
        f"Only Repo-Map is significantly hurt ({g('LeakLocRepoMapDelta')} pp). VersionRAG already led under the leaky protocol "
        f"({g('LocRecLeakVrag')}% vs {g('LocRecLeakChrono')}%).",
        "",
        f"**End-to-end local LLMs** (n={g('NLLM')} per answerer, judge {g('JudgeModel')} for all, temperature {g('LLMTemp')}, seed {g('LLMSeed')}). Deterministic / judged accuracy with ChronoGraphRAG vs VersionRAG context:",
        "",
        "| Answerer | ChronoGraphRAG det / judge | VersionRAG det / judge | Paired det [CI] | Paired judge [CI] | Refusals (of " + g("NLLMRows") + ") |",
        "|---|---|---|---|---|---|",
    ]
    for model, key in (("qwen3:4b", "QwenFour"), ("gemma3:4b", "GemmaThree"), ("qwen2.5-coder:3b", "QwenCoder"), ("gemma4:e4b", "GemmaFour")):
        lines.append(
            f"| `{model}` | {g(f'LLMDet{key}Chrono')} / {g(f'LLMJudge{key}Chrono')} | {g(f'LLMDet{key}Vrag')} / {g(f'LLMJudge{key}Vrag')} | "
            f"{g(f'LLMPairedDet{key}')} {g(f'LLMPairedDet{key}CI')} | {g(f'LLMPairedJudge{key}')} {g(f'LLMPairedJudge{key}CI')} | {g(f'LLMRefusals{key}')} |"
        )
    lines += [
        "",
        f"The paired tests favour ChronoGraphRAG for {g('LLMNSigPaired')} of {g('LLMNAnswerers')} answerers, but the marginal 95% CIs of the two systems overlap for every answerer. "
        f"Naive baselines (Full-File Grep, Dense Snapshot) reach at most {g('LLMDetNaiveMax')}% deterministic / {g('LLMJudgeNaiveMax')}% judged.",
        "",
        f"**Hot-Chunk Cache** ({g('NHotQueries')} HistoryQA queries × 3 turns, hardware-specific): {g('HotColdMs')} ms cold → {g('HotWarmMs')} ms warm, "
        f"{g('HotSpeedup')}× speedup, {g('HotSavings')}% cumulative token savings vs full-file reads. The warm turns repeat the same queries.",
        "",
        f"**Index** ({g('NRepos')} pinned repos, {g('IdxCommitsNew')} commits): {g('IdxOccNew')} chunk occurrences → {g('IdxUniqueNew')} unique embedded chunks "
        f"({g('IdxDedupNew')}% dedup); graph {g('IdxNodesNew')} nodes / {g('IdxEdgesNew')} edges. Without AST chunking: {g('IdxUniqueNoAST')} unique chunks ({g('IdxChunkRatioNoAST')}×).",
        "",
        END,
    ]
    return "\n".join(lines)


def render(readme: Path, nums: Path) -> str:
    text = readme.read_text()
    if BEGIN not in text or END not in text:
        raise SystemExit(f"{readme}: markers not found")
    pre, rest = text.split(BEGIN, 1)
    _, post = rest.split(END, 1)
    return pre + block(nums) + post


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--readme", type=Path, default=PROJECT_ROOT / "README.md")
    ap.add_argument("--numbers", type=Path, default=PROJECT_ROOT / "report" / "numbers.json")
    ap.add_argument("--check", action="store_true", help="exit 1 if the README block is stale")
    args = ap.parse_args()
    new = render(args.readme, args.numbers)
    if args.check:
        ok = new == args.readme.read_text()
        print("README results block is " + ("fresh" if ok else "STALE"))
        sys.exit(0 if ok else 1)
    args.readme.write_text(new)
    print(f"README results block written ({args.readme})")


if __name__ == "__main__":
    main()
