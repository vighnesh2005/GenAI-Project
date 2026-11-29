"""Structural check of generated LaTeX tables (no TeX installation needed).

For every *.tex in the tables dir: balanced braces, matching begin/end environments, each data row
has as many cells as the tabular column spec, and the caption states an n. Also regenerates the
tables from a tiny synthetic results dir to check the generator end-to-end.

Run: python -m tests.test_tables_latex [--tables-dir paper/tables]
"""

from __future__ import annotations

import argparse
import json
import re
import tempfile
from pathlib import Path

from src.config import PAPER_DIR


def check_dir(tables_dir: Path) -> int:
    files = sorted(Path(tables_dir).glob("*.tex"))
    for p in files:
        s = p.read_text(encoding="utf-8")
        depth = 0
        for ch in s.replace("\\{", "").replace("\\}", ""):
            depth += ch == "{"
            depth -= ch == "}"
            assert depth >= 0, f"{p.name}: unbalanced }}"
        assert depth == 0, f"{p.name}: unbalanced {{"
        for env in ("table", "table*", "tabular"):
            assert s.count(f"\\begin{{{env}}}") == s.count(f"\\end{{{env}}}"), f"{p.name}: {env} begin/end mismatch"
        ncol = len(re.search(r"\\begin\{tabular\}\{@\{\}(lr*)@\{\}\}", s).group(1))
        body = s.split("\\midrule", 1)[1].split("\\bottomrule")[0]
        for ln in body.splitlines():
            ln = ln.strip()
            if not ln or ln.startswith(("\\midrule", "\\multicolumn")):
                continue
            cells = re.split(r"(?<!\\)&", ln.rstrip("\\").rstrip())
            assert len(cells) == ncol, f"{p.name}: {len(cells)} cells vs {ncol} columns: {ln[:80]}"
        cap = re.search(r"\\caption\{(.*)\}\n", s).group(1)
        assert "$n" in cap, f"{p.name}: caption does not state n"
    return len(files)


def test_generator_on_synthetic() -> None:
    from src.eval.generate_figures_and_tables import Inputs, generate

    blk = lambda v: {"mean": v, "ci_low": v, "ci_high": v}  # noqa: E731
    loc = {s: {b: {"n": 3, "sym_recall": blk(0.5), "sym_precision": blk(0.2), "sym_f1": blk(0.3), "mrr": blk(0.4), "file_recall": blk(0.6)} for b in ("2000", "4000")} for s in ("dense_snapshot", "chronographrag", "chrono_no_deps")}
    cpl = {s: {b: {"n": 3, "cluster_recall": blk(0.5), "cluster_precision": blk(0.2), "cluster_f1": blk(0.3), "full_cluster_hit": blk(0.1), "token_savings_pct": blk(0.6)} for b in ("2000", "4000")} for s in ("dense_snapshot", "chronographrag")}
    with tempfile.TemporaryDirectory() as td:
        R = Path(td) / "results"
        R.mkdir()
        for name in ("chronograph_summary_asof_answerable_localization-coupling.json", "chronograph_summary_leaky_answerable_localization-coupling.json"):
            (R / name).write_text(json.dumps({"localization": loc, "coupling": cpl}))
        inp = Inputs(R, R / "archive_original", Path(td) / "nope", Path(td) / "nope0", Path(td) / "b", Path(td) / "b0")
        w = generate(inp, Path(td) / "tables", Path(td) / "figs", Path(td) / "R.md")
        assert {"localization.tex", "coupling.tex", "leaky_vs_asof.tex"} <= set(w["tables"]), w
        tex = (Path(td) / "tables" / "localization.tex").read_text()
        assert "$n=3$" in tex and "\\textbf{50.0}" in tex
        assert check_dir(Path(td) / "tables") == len(w["tables"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tables-dir", type=Path, default=PAPER_DIR / "tables")
    args = ap.parse_args()
    test_generator_on_synthetic()
    print("[PASS] test_generator_on_synthetic")
    if args.tables_dir.exists():
        print(f"[PASS] {check_dir(args.tables_dir)} tables in {args.tables_dir} structurally valid")
    print("[PASS] test_tables_latex")


if __name__ == "__main__":
    main()
