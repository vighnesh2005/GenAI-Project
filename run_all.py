"""One-command end-to-end ChronoGraphRAG pipeline runner.

Localization / Coupling are evaluated in three configurations (see src/eval/eval_settings.py):
  primary   --setting asof  --questions answerable   (leakage-free, both settings on identical questions)
  primary   --setting leaky --questions answerable
  appendix  --setting leaky --questions all          (original 50-question protocol, for continuity;
                                                       written under the original file names)
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run_step(label: str, cmd: list[str]) -> None:
    print(f"\n=== {label} ===")
    t0 = time.perf_counter()
    subprocess.run(cmd, cwd=ROOT, check=True)
    print(f"--- {label} finished in {time.perf_counter() - t0:.2f}s ---")


def main() -> None:
    py = sys.executable
    repos = ["click", "flask", "httpx", "requests", "rich"]
    exp = [py, "-m", "src.eval.run_experiments"]
    chrono = [py, "-m", "src.eval.run_chronograph_eval"]
    run_step("1. Build AST ChronoGraphRAG Index (5 pinned repos x 200 commits)", [py, "-m", "src.indexer.cli", "--repos", *repos, "--commits", "200"])
    run_step("2. Build No-AST Ablation Index", [py, "-m", "src.indexer.cli", "--repos", *repos, "--commits", "200", "--no-ast", "--index-dir", "data/index_no_ast"])
    run_step("3. Generate HistoryQA Benchmark (~200 Qs)", [py, "-m", "src.eval.build_historyqa", "--per-type", "50", "--sanity", "20"])
    run_step("4. Generate Localization Benchmark", [py, "-m", "src.eval.build_localization", "--n", "50"])
    run_step("5. Generate Multi-Function Coupling Benchmark", [py, "-m", "src.eval.build_coupling_bench", "--n", "50"])
    run_step("6a. Baselines: HistoryQA + Localization (appendix: leaky, all 50)", exp + ["--setting", "leaky", "--questions", "all"])
    run_step("6b. Baselines: Localization (primary: as-of, answerable)", exp + ["--sections", "localization", "--setting", "asof", "--questions", "answerable"])
    run_step("6c. Baselines: Localization (primary: leaky, answerable)", exp + ["--sections", "localization", "--setting", "leaky", "--questions", "answerable"])
    run_step("7a. ChronoGraphRAG suite incl. ablations (appendix: leaky, all 50)", chrono + ["--setting", "leaky", "--questions", "all"])
    run_step("7b. ChronoGraphRAG Localization + Coupling incl. ablations (primary: as-of)", chrono + ["--sections", "localization", "coupling", "--setting", "asof", "--questions", "answerable"])
    run_step("7c. ChronoGraphRAG Localization + Coupling incl. ablations (primary: leaky)", chrono + ["--sections", "localization", "coupling", "--setting", "leaky", "--questions", "answerable"])
    run_step("8. Run SHA-Free Stress Test", [py, "-m", "src.eval.run_nosha_eval"])
    run_step("9. Generate Figures & Results Markdown", [py, "-m", "src.eval.generate_figures_and_tables"])
    print(
        "\nWARNING: generate_figures_and_tables still reads experiment_summary.json / chronograph_summary.json,"
        " i.e. the APPENDIX configuration (leaky, all 50) for Localization/Coupling. The primary tables come from"
        " *_asof_answerable_* and *_leaky_answerable_* files and are not yet wired into the figures/tables script."
    )
    print("\nAll pipeline stages completed! See results/ and paper/GenAI_IIITDM2026.tex")


if __name__ == "__main__":
    main()
