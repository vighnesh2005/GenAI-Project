"""One-command end-to-end ChronoGraphRAG pipeline runner.

Localization / Coupling are evaluated in three configurations (see src/eval/eval_settings.py):
  --setting asof  --questions answerable   leakage-free; the reported setting
  --setting leaky --questions answerable   same questions searched at HEAD, for comparison
  --setting leaky --questions all          full-question run; also produces HistoryQA, SHA-free and hot-cache results
SWE-bench Lite and the end-to-end LLM evaluation are run separately (see README.md).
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
    run_step("6a. Baselines: HistoryQA + Localization (leaky, all questions)", exp + ["--setting", "leaky", "--questions", "all"])
    run_step("6b. Baselines: Localization (as-of, answerable)", exp + ["--sections", "localization", "--setting", "asof", "--questions", "answerable"])
    run_step("6c. Baselines: Localization (leaky, answerable)", exp + ["--sections", "localization", "--setting", "leaky", "--questions", "answerable"])
    run_step("7a. ChronoGraphRAG suite incl. ablations (leaky, all questions)", chrono + ["--setting", "leaky", "--questions", "all"])
    run_step("7b. ChronoGraphRAG Localization + Coupling incl. ablations (as-of, answerable)", chrono + ["--sections", "localization", "coupling", "--setting", "asof", "--questions", "answerable"])
    run_step("7c. ChronoGraphRAG Localization + Coupling incl. ablations (leaky, answerable)", chrono + ["--sections", "localization", "coupling", "--setting", "leaky", "--questions", "answerable"])
    run_step("8. Run SHA-Free Stress Test", [py, "-m", "src.eval.run_nosha_eval"])
    run_step("9. Generate Figures, LaTeX tables (results/tables) & results/RESULTS.md", [py, "-m", "src.eval.generate_figures_and_tables"])
    print("\nAll pipeline stages completed. See results/RESULTS.md")


if __name__ == "__main__":
    main()
