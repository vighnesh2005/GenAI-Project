"""Generate figures, LaTeX tables (paper/tables/*.tex) and results/RESULTS.md from saved result JSONs.

Main tables / figures read the PRIMARY files (Localization / Coupling: as-of, answerable subset); the
leaky/answerable run is shown next to as-of wherever settings are compared. Appendix tables read
results/archive_original/ ("as originally reported, v0 index") and the new leaky/all run
("original protocol, fixed index"). Every caption states n, budget and setting; the best value per
column (within each row group) is bolded automatically. Inputs that are missing are reported and the
corresponding table/figure is skipped - nothing is filled in by hand.

Usage: python -m src.eval.generate_figures_and_tables [--results-dir ...] [--tables-dir ...]
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from src.config import BENCHMARK_DIR, DATA_DIR, FIGURES_DIR, INDEX_DIR, PAPER_DIR, RESULTS_DIR, ensure_dirs  # noqa: E402

SYSTEM_LABELS = {
    "full_file_grep": "Full-File Grep",
    "grep_sliding_window": "Grep + Window",
    "repo_map_pagerank": "Repo-Map (PageRank)",
    "dense_snapshot": "Dense Snapshot",
    "bm25_only": "BM25-Only",
    # versionrag = router decides the mode (run_experiments); versionrag_flat = same retriever forced to
    # CURRENT mode in the chronograph Localization/Coupling suites (in the LLM eval it is auto-routed).
    "versionrag": "VersionRAG (Flat, auto-routed)",
    "versionrag_flat": "VersionRAG (Flat, CURRENT)",
    "chrono_graph_only": "ChronoGraph (Flat Graph)",
    "chrono_flat_graph": "ChronoGraph (Flat Graph)",
    "chronograph_no_rerank": "ChronoGraph (Flat Graph)",
    "chrono_msmarco": "ChronoGraph (+MS-MARCO)",
    "chronograph_msmarco": "ChronoGraph (+MS-MARCO)",
    "chronographrag": "ChronoGraphRAG (Ours)",
    "ablation_no_ast": "w/o AST Chunking",
    "ablation_no_router": "w/o Query Router",
    "ablation_no_lineage": "w/o Lineage",
    "ablation_no_hybrid": "w/o Hybrid (Dense only)",
    "chrono_no_deps": "w/o Dependency Edges (D3)",
    "chrono_no_temporal": "w/o Temporal Edges (D4)",
    "chrono_no_hier": "w/o Hierarchical Pruning",
}

# Reference categorical palette (dataviz skill references/palette.md, light mode), fixed slot order.
# Colour follows the entity (system), never its rank, so a system keeps its hue in every figure.
PALETTE = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
SYSTEM_COLOR = {
    "chronographrag": PALETTE[0],
    "versionrag": PALETTE[1],
    "versionrag_flat": PALETTE[1],
    "dense_snapshot": PALETTE[2],
    "bm25_only": PALETTE[3],
    "full_file_grep": PALETTE[4],
    "grep_sliding_window": PALETTE[5],
    "repo_map_pagerank": PALETTE[6],
    "chrono_flat_graph": PALETTE[7],
}
INK, INK_2, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"

LOC_SYSTEMS = ["full_file_grep", "grep_sliding_window", "repo_map_pagerank", "dense_snapshot", "bm25_only", "versionrag", "versionrag_flat", "chrono_flat_graph", "chrono_msmarco", "chronographrag"]
CORE_ABLATIONS = ["ablation_no_router", "ablation_no_lineage", "ablation_no_hybrid", "ablation_no_ast"]
GRAPH_ABLATIONS = ["chrono_no_deps", "chrono_no_temporal", "chrono_no_hier"]
CPL_SYSTEMS = ["full_file_grep", "repo_map_pagerank", "dense_snapshot", "versionrag_flat", "chrono_flat_graph", "chrono_msmarco", "chronographrag"]
HQA_SYSTEMS = ["full_file_grep", "grep_sliding_window", "dense_snapshot", "bm25_only", "versionrag", "chronographrag"]
LLM_STEMS = [("qwen3:4b", "llm_eval_qwen3_4b"), ("gemma3:4b", "llm_eval_gemma3_4b"), ("qwen2.5-coder:3b", "llm_eval_qwen25coder3b"), ("gemma4:e4b", "llm_eval_gemma4_e4b")]
ARCHIVE_LLM_STEMS = [("qwen3:4b", "llm_eval"), ("gemma3:4b", "llm_eval_gemma3_4b"), ("qwen2.5-coder:3b", "llm_eval_qwen25coder3b"), ("gemma4:e4b", "llm_eval_gemma4_e4b")]
LLM_SYSTEMS = ["full_file_grep", "dense_snapshot", "versionrag_flat", "chronographrag"]

ORIG = "as originally reported, v0 index"
FIXED = "original protocol, fixed index"


def label(s: str, ctx: str = "") -> str:
    if ctx in ("llm", "nosha") and s == "versionrag_flat":
        return SYSTEM_LABELS["versionrag"]  # called with mode="auto" there: same configuration as versionrag
    return SYSTEM_LABELS.get(s, s)


# ----------------------------------------------------------------------------- inputs
class Inputs:
    """Loads every result file once; records which were found / missing."""

    def __init__(self, results_dir: Path, archive_dir: Path, index_v1: Path, index_v0: Path, bench_v1: Path, bench_v0: Path) -> None:
        self.found: List[str] = []
        self.missing: List[str] = []
        R, A = Path(results_dir), Path(archive_dir)
        self.exp_appx = self._j(R / "experiment_summary.json")
        self.exp_asof = self._j(R / "experiment_summary_asof_answerable_localization.json")
        self.exp_leak = self._j(R / "experiment_summary_leaky_answerable_localization.json")
        self.chr_appx = self._j(R / "chronograph_summary.json")
        self.chr_asof = self._j(R / "chronograph_summary_asof_answerable_localization-coupling.json")
        self.chr_leak = self._j(R / "chronograph_summary_leaky_answerable_localization-coupling.json")
        self.nosha = self._j(R / "nosha_summary.json")
        self.swe = self._j(R / "swebench_lite_summary.json")
        self.llm = {m: self._j(R / f"{stem}_summary.json") for m, stem in LLM_STEMS}
        self.a_exp = self._j(A / "experiment_summary.json")
        self.a_chr = self._j(A / "chronograph_summary.json")
        self.a_nosha = self._j(A / "nosha_summary.json")
        self.a_swe = self._j(A / "swebench_lite_summary.json")
        self.a_llm = {m: self._j(A / f"{stem}_summary.json") for m, stem in ARCHIVE_LLM_STEMS}
        self.idx = {v: (self._j(d / "index_report.json"), self._j(d / "graph4d_stats.json")) for v, d in (("v0", Path(index_v0)), ("v1", Path(index_v1)))}
        self.bench_n = {v: self._count(d) for v, d in (("v0", Path(bench_v0)), ("v1", Path(bench_v1)))}

    def _j(self, p: Path) -> Optional[Dict]:
        if p.exists():
            self.found.append(str(p))
            return json.loads(p.read_text(encoding="utf-8"))
        self.missing.append(str(p))
        return None

    @staticmethod
    def _count(d: Path) -> Dict[str, int]:
        out = {}
        for name in ("historyqa_eval", "localization", "coupling", "swebench_lite_30"):
            p = d / f"{name}.jsonl"
            if p.exists():
                out[name] = sum(1 for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip())
        return out


def merge_systems(*sections: Optional[Dict]) -> Dict[str, Dict]:
    """Merge {system: {budget: block}} dicts; the first file that has a system wins."""
    out: Dict[str, Dict] = {}
    for sec in sections:
        for s, v in (sec or {}).items():
            out.setdefault(s, v)
    return out


def sec(summary: Optional[Dict], key: str) -> Dict:
    return (summary or {}).get(key) or {}


def block_n(systems: Dict[str, Dict], budget: str = "2000", fallback: Optional[int] = None) -> Optional[int]:
    ns = {blk[budget].get("n") for blk in systems.values() if budget in blk and blk[budget].get("n") is not None}
    if len(ns) == 1:
        return ns.pop()
    if len(ns) > 1:
        return None  # mixed n would be a bug upstream; caption then says "n varies"
    return fallback


def ci(blk: Optional[Dict], metric: str, scale: float = 100.0) -> Optional[Tuple[float, float, float]]:
    if not blk or metric not in blk or not isinstance(blk[metric], dict):
        return None
    m = blk[metric]
    return (m["mean"] * scale, m.get("ci_low", m["mean"]) * scale, m.get("ci_high", m["mean"]) * scale)


def mean(blk: Optional[Dict], metric: str, scale: float = 100.0) -> Optional[float]:
    c = ci(blk, metric, scale)
    return None if c is None else c[0]


def at(systems: Dict, s: str, budget: str = "2000") -> Optional[Dict]:
    return (systems.get(s) or {}).get(budget)


# ----------------------------------------------------------------------------- tables
@dataclass
class Col:
    header: str
    get: Callable[[object], object]  # row payload -> float | (mean, lo, hi) | str | None
    fmt: str = "f1"  # f1 | f3 | int | ci | str | signed
    best: Optional[str] = "max"  # max | min | None


@dataclass
class Table:
    name: str
    caption: str
    cols: List[Col]
    groups: List[Tuple[str, List[Tuple[str, object]]]]  # (group title or "", [(row label, payload)])
    wide: bool = False
    notes: List[str] = field(default_factory=list)
    first_header: str = "System"

    def _value(self, col: Col, payload: object) -> object:
        try:
            return col.get(payload)
        except (KeyError, TypeError, AttributeError):
            return None

    @staticmethod
    def _num(v: object) -> Optional[float]:
        if isinstance(v, tuple):
            return v[0]
        if isinstance(v, (int, float)) and not (isinstance(v, float) and math.isnan(v)):
            return float(v)
        return None

    def _best(self, col: Col, rows: List[Tuple[str, object]]) -> Optional[float]:
        if col.best is None:
            return None
        vals = [self._num(self._value(col, p)) for _, p in rows]
        vals = [round(v, 1 if col.fmt in ("f1", "ci", "signed") else 3) for v in vals if v is not None]
        if len(vals) < 2:
            return None
        return max(vals) if col.best == "max" else min(vals)

    @staticmethod
    def _fmt(v: object, fmt: str, bold: bool, latex: bool) -> str:
        if v is None:
            return "--" if latex else "—"
        b = (lambda s: f"\\textbf{{{s}}}") if latex else (lambda s: f"**{s}**")
        if fmt == "str":
            return str(v)
        if fmt == "ci" and isinstance(v, tuple):
            m, lo, hi = v
            head = b(f"{m:.1f}") if bold else f"{m:.1f}"
            return f"{head} {{\\scriptsize[{lo:.1f}, {hi:.1f}]}}" if latex else f"{head} [{lo:.1f}, {hi:.1f}]"
        x = float(v[0] if isinstance(v, tuple) else v)  # type: ignore[index, arg-type]
        if fmt == "auto":  # integers with thousands separators, fractions with 2 decimals
            fmt = "int" if float(x).is_integer() else "f2"
        s = {"f1": f"{x:.1f}", "f2": f"{x:.2f}", "f3": f"{x:.3f}", "int": f"{x:,.0f}", "signed": f"{x:+.1f}"}.get(fmt, f"{x:.1f}")
        if latex and fmt == "int":
            s = s.replace(",", "{,}")
        return b(s) if bold else s

    def _cells(self, latex: bool) -> List[Tuple[str, Optional[List[str]]]]:
        out: List[Tuple[str, Optional[List[str]]]] = []
        for title, rows in self.groups:
            if title:
                out.append((title, None))
            bests = [self._best(c, rows) for c in self.cols]
            for lab, payload in rows:
                cells = []
                for c, bst in zip(self.cols, bests):
                    v = self._value(c, payload)
                    n = self._num(v)
                    is_best = bst is not None and n is not None and round(n, 1 if c.fmt in ("f1", "ci", "signed") else 3) == bst
                    cells.append(self._fmt(v, c.fmt, is_best, latex))
                out.append((lab, cells))
        return out

    def latex(self) -> str:
        env = "table*" if self.wide else "table"
        esc = lambda s: s.replace("%", "\\%").replace("&", "\\&").replace("_", "\\_").replace("#", "\\#")  # noqa: E731
        lines = [
            f"% Auto-generated by src/eval/generate_figures_and_tables.py - do not edit by hand.",
            f"\\begin{{{env}}}[t]",
            "\\centering",
            "\\small",
            f"\\caption{{{self.caption}}}",
            f"\\label{{tab:{self.name}}}",
            "\\setlength{\\tabcolsep}{4pt}",
            f"\\begin{{tabular}}{{@{{}}l{'r' * len(self.cols)}@{{}}}}",
            "\\toprule",
            " & ".join([self.first_header] + [esc(c.header) for c in self.cols]) + " \\\\",
            "\\midrule",
        ]
        first = True
        for lab, cells in self._cells(latex=True):
            if cells is None:
                if not first:
                    lines.append("\\midrule")
                lines.append(f"\\multicolumn{{{len(self.cols) + 1}}}{{@{{}}l}}{{\\textit{{{esc(lab)}}}}} \\\\")
            else:
                lines.append(" & ".join([esc(lab)] + cells) + " \\\\")
            first = False
        lines += ["\\bottomrule", "\\end{tabular}"]
        for n in self.notes:
            lines.append(f"\\par\\smallskip\\footnotesize {esc(n)}")
        lines.append(f"\\end{{{env}}}")
        return "\n".join(lines) + "\n"

    def markdown(self) -> str:
        lines = [f"**Table ({self.name}).** {self.caption}", "", f"| {self.first_header} | " + " | ".join(c.header for c in self.cols) + " |", "| --- |" + " ---: |" * len(self.cols)]
        for lab, cells in self._cells(latex=False):
            lines.append(f"| *{lab}* |" + " |" * len(self.cols) if cells is None else f"| {lab} | " + " | ".join(cells) + " |")
        lines += [f"\n{n}" for n in self.notes]
        return "\n".join(lines) + "\n"


def n_str(n: Optional[int]) -> str:
    return f"$n={n}$" if n is not None else "$n$ varies"


def hardware(summary: Optional[Dict]) -> str:
    env = (summary or {}).get("environment") or {}
    gpu = env.get("gpu") or {}
    dev = (env.get("devices_loaded") or {}).get("embedder") or env.get("device_resolved") or "unknown device"
    g = f"{gpu.get('name')} {gpu.get('vram_gib')} GiB" if gpu.get("cuda_available") else "no GPU"
    return f"embedder on {dev}; {g}; {env.get('cpu', 'unknown CPU')}" if env else "hardware not recorded"


# --- individual tables ------------------------------------------------------
def t_index(inp: Inputs) -> Optional[Table]:
    (r0, g0), (r1, g1) = inp.idx["v0"], inp.idx["v1"]
    if not (r1 and g1):
        return None
    stats = [
        ("Commits scanned", lambda r, g: r["global_stats"]["commits_scanned"]),
        ("Chunk occurrences", lambda r, g: r["global_stats"]["total_chunk_occurrences"]),
        ("Unique embedded chunks", lambda r, g: r["global_stats"]["unique_chunks_embedded"]),
        ("Dedup (%)", lambda r, g: r["global_stats"]["dedup_ratio"] * 100.0),
        ("HEAD chunks", lambda r, g: r["global_stats"]["head_chunks"]),
        ("Lineage rows", lambda r, g: r["global_stats"]["lineage_rows"]),
        ("Index size (MB)", lambda r, g: r["global_stats"]["index_size_mb"]),
        ("Graph nodes", lambda r, g: g["total_nodes"]),
        ("Graph edges", lambda r, g: g["total_edges"]),
    ] + [(f"  {t}", (lambda t: lambda r, g: g["edges_by_type"].get(t, 0))(t)) for t in ("CONTAINS", "CALLS", "IMPORTS", "INHERITS", "EVOLVES_TO", "CO_CHANGED_WITH", "RENAMED_FROM")]
    rows = []
    for name, f in stats:
        v0 = f(r0, g0) if (r0 and g0) else None
        v1 = f(r1, g1)
        rows.append((name, (v0, v1)))
    cols = [
        Col("v0 (bug)", lambda p: p[0], "auto", None),
        Col("v1 (fixed)", lambda p: p[1], "auto", None),
        Col("Delta", lambda p: None if p[0] is None else round(p[1] - p[0], 2), "auto", None),
    ]
    return Table(
        "index_stats",
        "Index and 4-axis graph statistics before (v0, base-snapshot bug: \\texttt{git ls-tree} pathspec matched no files) and after (v1) the indexer fix. "
        f"Same 5 pinned repos, $n={r1['global_stats']['commits_scanned']}$ commits; no budget or setting applies (index build). "
        "Embedding time is hardware-dependent and omitted.",
        cols,
        [("", rows)],
        first_header="Statistic",
    )


def t_historyqa(inp: Inputs) -> Optional[Table]:
    hqa = merge_systems(sec(inp.exp_appx, "historyqa"), sec(inp.chr_appx, "historyqa"))
    if not hqa:
        return None
    nosha = merge_systems(sec(inp.nosha, "systems"), sec(inp.chr_appx, "nosha_2k"))
    n_h = block_n(hqa, fallback=(inp.exp_appx or {}).get("historyqa_n"))
    n_s = (inp.nosha or {}).get("n_questions")
    rows = [(label(s), s) for s in HQA_SYSTEMS + CORE_ABLATIONS if s in hqa]
    cols = [
        Col("Sym Rec", lambda s: mean(at(hqa, s), "sym_recall")),
        Col("Sym Prec", lambda s: mean(at(hqa, s), "sym_precision")),
        Col("Sym F1", lambda s: mean(at(hqa, s), "sym_f1")),
        Col("Exact-Ver", lambda s: ci(at(hqa, s), "exact_version"), "ci"),
        Col("Answer", lambda s: ci(at(hqa, s), "answer_correct"), "ci"),
        Col("SHA-free Exact", lambda s: mean(nosha.get(s), "exact_version")),
        Col("SHA-free Answer", lambda s: mean(nosha.get(s), "answer_correct")),
    ]
    main = [r for r in rows if r[1] not in CORE_ABLATIONS]
    abl = [r for r in rows if r[1] in CORE_ABLATIONS]
    return Table(
        "historyqa",
        f"HistoryQA ({n_str(n_h)}) and SHA-free stress test ({n_str(n_s)}) at a 2,000-token budget, \\%, 95\\% bootstrap CIs. "
        "History questions ask about past versions, so the as-of protocol does not apply; v1 (fixed) index. "
        "SHA-free covers the systems run by the SHA-free scripts (others: --).",
        cols,
        [("", main), ("Core ablations (VersionRAG)", abl)] if abl else [("", main)],
        wide=True,
    )


def t_historyqa_budgets(inp: Inputs) -> Optional[Table]:
    hqa = merge_systems(sec(inp.exp_appx, "historyqa"), sec(inp.chr_appx, "historyqa"))
    budgets = [b for b in ("500", "1000", "2000", "4000", "8000") if any(b in (hqa.get(s) or {}) for s in hqa)]
    if not hqa or not budgets:
        return None
    rows = [(label(s), s) for s in ("dense_snapshot", "bm25_only", "versionrag", "chronographrag") if s in hqa]
    cols = [Col(f"Exact @{int(b)//1000 if int(b) >= 1000 else b}{'k' if int(b) >= 1000 else ''}", (lambda b: lambda s: mean(at(hqa, s, b), "exact_version"))(b)) for b in budgets]
    cols += [Col(f"Ans @{int(b)//1000 if int(b) >= 1000 else b}{'k' if int(b) >= 1000 else ''}", (lambda b: lambda s: mean(at(hqa, s, b), "answer_correct"))(b)) for b in budgets]
    return Table(
        "historyqa_budgets",
        f"HistoryQA exact-version and answer accuracy (\\%) across token budgets ({n_str(block_n(hqa))}); v1 index.",
        cols,
        [("", rows)],
        wide=True,
    )


def _loc_sections(exp: Optional[Dict], chr_: Optional[Dict]) -> Dict[str, Dict]:
    return merge_systems(sec(exp, "localization"), sec(chr_, "localization"))


def t_localization(inp: Inputs) -> Optional[Table]:
    loc = _loc_sections(inp.exp_asof, inp.chr_asof)
    if not loc:
        return None
    cols = [
        Col("Sym Rec @2k", lambda s: mean(at(loc, s), "sym_recall")),
        Col("Sym Prec", lambda s: mean(at(loc, s), "sym_precision")),
        Col("Sym F1", lambda s: mean(at(loc, s), "sym_f1")),
        Col("MRR", lambda s: mean(at(loc, s), "mrr", 1.0), "f3"),
        Col("File Rec", lambda s: mean(at(loc, s), "file_recall")),
        Col("Sym Rec @4k", lambda s: mean(at(loc, s, "4000"), "sym_recall")),
    ]
    groups = [
        ("", [(label(s), s) for s in LOC_SYSTEMS if s in loc]),
        ("Core ablations (VersionRAG)", [(label(s), s) for s in CORE_ABLATIONS if s in loc]),
        ("Graph ablations (ChronoGraphRAG)", [(label(s), s) for s in GRAPH_ABLATIONS if s in loc]),
    ]
    return Table(
        "localization",
        f"Bug-commit function localization, as-of setting (every system sees only the snapshot before the fixing commit), "
        f"answerable subset ({n_str(block_n(loc))}), 2,000-token budget unless noted, \\%.",
        cols,
        [g for g in groups if g[1]],
        wide=True,
    )


def t_coupling(inp: Inputs) -> Optional[Table]:
    cpl = sec(inp.chr_asof, "coupling")
    if not cpl:
        return None
    cols = [
        Col("Cluster Rec @2k", lambda s: mean(at(cpl, s), "cluster_recall")),
        Col("Cluster Prec", lambda s: mean(at(cpl, s), "cluster_precision")),
        Col("Cluster F1", lambda s: mean(at(cpl, s), "cluster_f1")),
        Col("Full Hit", lambda s: mean(at(cpl, s), "full_cluster_hit")),
        Col("Token Savings", lambda s: mean(at(cpl, s), "token_savings_pct")),
        Col("Cluster Rec @4k", lambda s: mean(at(cpl, s, "4000"), "cluster_recall")),
    ]
    groups = [
        ("", [(label(s), s) for s in CPL_SYSTEMS if s in cpl]),
        ("Graph ablations (ChronoGraphRAG)", [(label(s), s) for s in GRAPH_ABLATIONS if s in cpl]),
    ]
    return Table(
        "coupling",
        f"Multi-function coupling, as-of setting, answerable subset ({n_str(block_n(cpl))}), 2,000-token budget unless noted, \\%. "
        "Token savings are relative to the full ground-truth files at the parent snapshot. "
        "The core VersionRAG ablations are not part of the coupling suite.",
        cols,
        [g for g in groups if g[1]],
        wide=True,
    )


def t_leaky_vs_asof(inp: Inputs) -> Optional[Table]:
    la, ll = _loc_sections(inp.exp_asof, inp.chr_asof), _loc_sections(inp.exp_leak, inp.chr_leak)
    ca, cl = sec(inp.chr_asof, "coupling"), sec(inp.chr_leak, "coupling")
    if not (la and ll):
        return None
    systems = [s for s in LOC_SYSTEMS + GRAPH_ABLATIONS if s in la and s in ll]
    d = lambda a, b: None if (a is None or b is None) else a - b  # noqa: E731
    cols = [
        Col("Loc Rec leaky", lambda s: mean(at(ll, s), "sym_recall")),
        Col("Loc Rec as-of", lambda s: mean(at(la, s), "sym_recall")),
        Col("Delta", lambda s: d(mean(at(la, s), "sym_recall"), mean(at(ll, s), "sym_recall")), "signed", None),
        Col("Loc MRR leaky", lambda s: mean(at(ll, s), "mrr", 1.0), "f3"),
        Col("Loc MRR as-of", lambda s: mean(at(la, s), "mrr", 1.0), "f3"),
        Col("Cpl Rec leaky", lambda s: mean(at(cl, s), "cluster_recall")),
        Col("Cpl Rec as-of", lambda s: mean(at(ca, s), "cluster_recall")),
        Col("Delta", lambda s: d(mean(at(ca, s), "cluster_recall"), mean(at(cl, s), "cluster_recall")), "signed", None),
    ]
    return Table(
        "leaky_vs_asof",
        f"Leaky (search HEAD, which contains the fixing commit) vs.\\ as-of (snapshot before it) on identical questions: "
        f"localization {n_str(block_n(la))}, coupling {n_str(block_n(ca))}, 2,000-token budget, \\% (MRR in [0,1]). Delta = as-of $-$ leaky.",
        cols,
        [("", [(label(s), s) for s in systems])],
        wide=True,
    )


def t_swebench(inp: Inputs) -> Optional[Table]:
    ss = sec(inp.swe, "systems")
    if not ss:
        return None
    cols = [
        Col("File Rec @2k", lambda s: mean(at(ss, s), "file_recall")),
        Col("Sym Rec @2k", lambda s: mean(at(ss, s), "sym_recall")),
        Col("MRR @2k", lambda s: mean(at(ss, s), "mrr", 1.0), "f3"),
        Col("File Rec @4k", lambda s: mean(at(ss, s, "4000"), "file_recall")),
        Col("Sym Rec @4k", lambda s: mean(at(ss, s, "4000"), "sym_recall")),
    ]
    n = (inp.swe or {}).get("n_instances")
    return Table(
        "swebench",
        f"SWE-bench Lite localization ({n_str(n)} issues from requests, flask, seaborn, pylint, pytest), \\%. "
        "Each instance is indexed from its own checkout at the issue's base commit (no future code visible).",
        cols,
        [("", [(label(s), s) for s in ss])],
    )


def t_llm(inp: Inputs) -> Optional[Table]:
    present = [(m, s) for m, s in inp.llm.items() if s]
    if not present:
        return None
    any_s = present[0][1]
    groups = []
    for model, summ in present:
        rows = [(label(s, "llm"), (summ, s)) for s in LLM_SYSTEMS if s in summ["systems"]]
        groups.append((f"Answerer: {model}", rows))
    sysblk = lambda p: p[0]["systems"][p[1]]  # noqa: E731
    cols = [
        Col("Deterministic", lambda p: ci(sysblk(p), "det_correct"), "ci"),
        Col("LLM judge", lambda p: ci(sysblk(p), "judge_correct"), "ci"),
        Col("Agreement", lambda p: sysblk(p).get("judge_det_agreement", float("nan")) * 100.0, "f1", None),
        Col("Tokens sent", lambda p: mean(sysblk(p), "tokens_sent", 1.0), "int", None),
    ]
    judge = (any_s.get("judge") or {}).get("model", any_s.get("judge_model"))
    per_type = f" ({any_s['per_type']} per type)" if any_s.get("per_type") else ""
    return Table(
        "llm_eval",
        f"End-to-end answer accuracy with local LLMs (\\%, 95\\% bootstrap CIs): HistoryQA {n_str(any_s.get('n_questions'))}{per_type}, "
        f"history questions (as-of not applicable), {any_s.get('budget')}-token retrieval budget, judge {judge} for every answerer, "
        f"temperature {any_s.get('temperature')}, seed {any_s.get('seed')}. Agreement = share of answers where judge and deterministic score agree. "
        "Best value bolded within each answerer block.",
        cols,
        groups,
        wide=True,
    )


def t_hot_cache(inp: Inputs) -> Optional[Table]:
    hc = sec(inp.chr_appx, "hot_cache")
    if not hc:
        return None
    row = [("ChronoGraphRAG (cached)", hc)]
    cols = [
        Col("Cold (ms)", lambda h: h["cold_latency_ms"]["mean"], "f1", None),
        Col("Warm (ms)", lambda h: h["warm_latency_ms"]["mean"], "f3", None),
        Col("Speedup (x)", lambda h: h["speedup_x"], "f1", None),
        Col("Query hit rate", lambda h: h.get("query_cache_hit_rate", float("nan")) * 100.0, "f1", None),
        Col("Overall hit rate", lambda h: h["overall_hit_rate"] * 100.0, "f1", None),
        Col("Token savings", lambda h: h["token_savings_pct"], "f1", None),
    ]
    return Table(
        "hot_cache",
        f"Hot-Chunk Cache, $n={hc.get('n_queries', 20)}$ HistoryQA queries $\\times$ 3 turns (1 cold, 2 warm), 2,000-token budget, committed state (history questions; as-of not applicable). "
        f"Latencies are hardware-dependent: {hardware(inp.chr_appx)}. Run on a temporary index copy (index md5-unchanged: {hc.get('index_md5_unchanged', 'not recorded')}).",
        cols,
        [("", row)],
        wide=True,
    )


# --- appendix -----------------------------------------------------------------
def t_appendix(inp: Inputs) -> List[Table]:
    out: List[Table] = []
    nv0, nv1 = inp.bench_n["v0"], inp.bench_n["v1"]
    a_hqa = merge_systems(sec(inp.a_exp, "historyqa"), sec(inp.a_chr, "historyqa"))
    n_hqa = merge_systems(sec(inp.exp_appx, "historyqa"), sec(inp.chr_appx, "historyqa"))
    if a_hqa or n_hqa:
        systems = [s for s in HQA_SYSTEMS + CORE_ABLATIONS if s in a_hqa or s in n_hqa]
        out.append(
            Table(
                "appx_historyqa",
                f"Appendix: HistoryQA at 2k, \\% -- {ORIG} ($n={(inp.a_exp or {}).get('historyqa_n', nv0.get('historyqa_eval'))}$) vs.\\ {FIXED} ({n_str(block_n(n_hqa))}). "
                "The fixed index changes the sampled questions, so rows are not paired.",
                [
                    Col("Exact (orig.)", lambda s: mean(at(a_hqa, s), "exact_version")),
                    Col("Exact (fixed)", lambda s: mean(at(n_hqa, s), "exact_version")),
                    Col("Answer (orig.)", lambda s: mean(at(a_hqa, s), "answer_correct")),
                    Col("Answer (fixed)", lambda s: mean(at(n_hqa, s), "answer_correct")),
                ],
                [("", [(label(s), s) for s in systems])],
            )
        )
    a_loc = _loc_sections(inp.a_exp, inp.a_chr)
    n_loc = _loc_sections(inp.exp_appx, inp.chr_appx)
    if a_loc or n_loc:
        systems = [s for s in LOC_SYSTEMS + CORE_ABLATIONS + GRAPH_ABLATIONS if s in a_loc or s in n_loc]
        out.append(
            Table(
                "appx_localization",
                f"Appendix: localization, leaky protocol, all questions, 2k budget -- {ORIG} ($n={(inp.a_exp or {}).get('localization_n', nv0.get('localization'))}$) "
                f"vs.\\ {FIXED} ({n_str(block_n(n_loc))}).",
                [
                    Col("Sym Rec (orig.)", lambda s: mean(at(a_loc, s), "sym_recall")),
                    Col("Sym Rec (fixed)", lambda s: mean(at(n_loc, s), "sym_recall")),
                    Col("MRR (orig.)", lambda s: mean(at(a_loc, s), "mrr", 1.0), "f3"),
                    Col("MRR (fixed)", lambda s: mean(at(n_loc, s), "mrr", 1.0), "f3"),
                ],
                [("", [(label(s), s) for s in systems])],
            )
        )
    a_cpl, n_cpl = sec(inp.a_chr, "coupling"), sec(inp.chr_appx, "coupling")
    if a_cpl or n_cpl:
        systems = [s for s in CPL_SYSTEMS + ["chrono_graph_only"] + GRAPH_ABLATIONS if s in a_cpl or s in n_cpl]
        out.append(
            Table(
                "appx_coupling",
                f"Appendix: coupling, leaky protocol, all questions, 2k budget -- {ORIG} ($n={nv0.get('coupling', 'n/a')}$, archived benchmark file) "
                f"vs.\\ {FIXED} ({n_str(block_n(n_cpl))}).",
                [
                    Col("Cluster Rec (orig.)", lambda s: mean(at(a_cpl, s), "cluster_recall")),
                    Col("Cluster Rec (fixed)", lambda s: mean(at(n_cpl, s), "cluster_recall")),
                    Col("Full Hit (orig.)", lambda s: mean(at(a_cpl, s), "full_cluster_hit")),
                    Col("Full Hit (fixed)", lambda s: mean(at(n_cpl, s), "full_cluster_hit")),
                ],
                [("", [(label(s), s) for s in systems])],
            )
        )
    a_ss, n_ss = sec(inp.a_swe, "systems"), sec(inp.swe, "systems")
    if a_ss or n_ss:
        systems = list(dict.fromkeys(list(a_ss) + list(n_ss)))
        out.append(
            Table(
                "appx_swebench",
                f"Appendix: SWE-bench Lite at 2k, \\% -- {ORIG} ($n={(inp.a_swe or {}).get('n_instances', 'n/a')}$) vs.\\ rerun ({n_str((inp.swe or {}).get('n_instances'))}); same 30 instances.",
                [
                    Col("File Rec (orig.)", lambda s: mean(at(a_ss, s), "file_recall")),
                    Col("File Rec (rerun)", lambda s: mean(at(n_ss, s), "file_recall")),
                    Col("Sym Rec (orig.)", lambda s: mean(at(a_ss, s), "sym_recall")),
                    Col("Sym Rec (rerun)", lambda s: mean(at(n_ss, s), "sym_recall")),
                ],
                [("", [(label(s), s) for s in systems])],
            )
        )
    groups = []
    for model, summ in inp.a_llm.items():
        if summ:
            groups.append((f"Answerer: {model} (judge {summ.get('judge_model')}, $n={summ.get('n_questions')}$)", [(label(s), (summ, s)) for s in summ["systems"]]))
    if groups:
        sysblk = lambda p: p[0]["systems"][p[1]]  # noqa: E731
        out.append(
            Table(
                "appx_llm_eval",
                f"Appendix: end-to-end LLM accuracy {ORIG} (\\%, 95\\% CIs), "
                f"{n_str(({s.get('n_questions') for s in inp.a_llm.values() if s} or {None}).pop() if len({s.get('n_questions') for s in inp.a_llm.values() if s}) == 1 else None)} HistoryQA questions per answerer, "
                "2k budget, history questions. Judges as recorded in the original files (row groups).",
                [Col("Deterministic", lambda p: ci(sysblk(p), "det_correct"), "ci"), Col("LLM judge", lambda p: ci(sysblk(p), "judge_correct"), "ci")],
                groups,
            )
        )
    return out


# ----------------------------------------------------------------------------- compact (paper) tables
# Four tables sized for the 6-page report (--paper). Same inputs, helpers and rounding as the full tables;
# the full tables stay in RESULTS.md / paper/tables.
COMPACT_LABELS = {"versionrag": "VersionRAG (Flat)", "versionrag_flat": "VersionRAG (Flat)", "chrono_flat_graph": "Flat Graph variant",
                  "chronograph_no_rerank": "Flat Graph variant", "chrono_msmarco": "+MS-MARCO variant", "chronograph_msmarco": "+MS-MARCO variant",
                  "chronographrag": "ChronoGraphRAG (ours)", "chrono_no_deps": "w/o dependency edges", "chrono_no_temporal": "w/o temporal edges",
                  "chrono_no_hier": "w/o hier. pruning", "ablation_no_router": "w/o router", "ablation_no_lineage": "w/o lineage",
                  "ablation_no_hybrid": "w/o hybrid (dense only)", "ablation_no_ast": "w/o AST chunking", "repo_map_pagerank": "Repo-Map (PageRank)"}


def clabel(s: str) -> str:
    return COMPACT_LABELS.get(s, SYSTEM_LABELS.get(s, s))


def tc_historyqa(inp: Inputs, an: Optional[Dict] = None) -> Optional[Table]:
    hqa = merge_systems(sec(inp.exp_appx, "historyqa"), sec(inp.chr_appx, "historyqa"))
    if not hqa:
        return None
    nos = merge_systems(sec(inp.nosha, "systems"), sec(inp.chr_appx, "nosha_2k"))
    main = [(clabel(s), s) for s in ("full_file_grep", "grep_sliding_window", "dense_snapshot", "bm25_only", "versionrag", "chronographrag") if s in hqa]
    abl = [(clabel(s), s) for s in CORE_ABLATIONS if s in hqa]
    cols = [
        Col("Exact", lambda s: mean(at(hqa, s), "exact_version")),
        Col("Answer", lambda s: mean(at(hqa, s), "answer_correct")),
        Col("SF Exact", lambda s: mean(nos.get(s), "exact_version")),
        Col("SF Answer", lambda s: mean(nos.get(s), "answer_correct")),
    ]
    return Table(
        "c_historyqa",
        f"HistoryQA ({n_str(block_n(hqa))}) and SHA-free (SF, {n_str((inp.nosha or {}).get('n_questions'))}) at a 2,000-token budget, \\%: "
        "exact-version accuracy and answer present in the packed context. Core ablations remove one component from VersionRAG (Flat). "
        "--: not run in the SHA-free suite.",
        cols,
        [("", main), ("Ablations of VersionRAG (Flat)", abl)],
    )


def tc_loc_cpl(inp: Inputs, an: Optional[Dict] = None) -> Optional[Table]:
    la, ll = _loc_sections(inp.exp_asof, inp.chr_asof), _loc_sections(inp.exp_leak, inp.chr_leak)
    ca, cl = sec(inp.chr_asof, "coupling"), sec(inp.chr_leak, "coupling")
    if not (la and ca):
        return None
    # row payload: (localization key, coupling key); VersionRAG is auto-routed in the localization suite and
    # forced to CURRENT in the coupling suite (the two suites' own configurations).
    main = [("full_file_grep", "full_file_grep"), ("grep_sliding_window", None), ("repo_map_pagerank", "repo_map_pagerank"), ("dense_snapshot", "dense_snapshot"),
            ("bm25_only", None), ("versionrag", "versionrag_flat"), ("chrono_flat_graph", "chrono_flat_graph"), ("chrono_msmarco", "chrono_msmarco"), ("chronographrag", "chronographrag")]
    abl = [(s, s) for s in GRAPH_ABLATIONS]
    L = lambda S, p, m, sc=100.0: mean(at(S, p[0]), m, sc) if p[0] else None  # noqa: E731
    C = lambda S, p, m: mean(at(S, p[1]), m) if p[1] else None  # noqa: E731
    cols = [
        Col("Loc Rec", lambda p: L(la, p, "sym_recall")),
        Col("Loc MRR", lambda p: L(la, p, "mrr", 1.0), "f3"),
        Col("Loc Rec (leaky)", lambda p: L(ll, p, "sym_recall"), "f1", None),
        Col("Cpl Rec", lambda p: C(ca, p, "cluster_recall")),
        Col("Cpl Full Hit", lambda p: C(ca, p, "full_cluster_hit")),
        Col("Cpl Rec (leaky)", lambda p: C(cl, p, "cluster_recall"), "f1", None),
    ]
    return Table(
        "c_loc_cpl",
        f"Bug localization (Loc, {n_str(block_n(la))}) and multi-function coupling (Cpl, {n_str(block_n(ca))}), as-of setting on the answerable subset, "
        "2,000-token budget, \\% (MRR in [0,1]). Leaky columns: the same questions searched at HEAD (not bolded). "
        "Localization: symbol hit rate and MRR; coupling: share of co-modified functions retrieved and all of them retrieved. "
        "VersionRAG (Flat) is auto-routed in the localization suite and forced to current-code mode in the coupling suite. --: not run in that suite.",
        cols,
        [("", [(clabel(p[0]), p) for p in main]), ("Graph ablations of ChronoGraphRAG", [(clabel(p[0]), p) for p in abl])],
        wide=True,
    )


def tc_swebench(inp: Inputs, an: Optional[Dict] = None) -> Optional[Table]:
    ss = sec(inp.swe, "systems")
    if not ss:
        return None
    rows = [(clabel(s), s) for s in ("bm25_only", "dense_snapshot", "versionrag_flat", "chronograph_no_rerank", "chronograph_msmarco", "chronographrag") if s in ss]
    cols = [
        Col("File @2k", lambda s: mean(at(ss, s), "file_recall")),
        Col("Sym @2k", lambda s: mean(at(ss, s), "sym_recall")),
        Col("File @4k", lambda s: mean(at(ss, s, "4000"), "file_recall")),
        Col("Sym @4k", lambda s: mean(at(ss, s, "4000"), "sym_recall")),
    ]
    return Table(
        "c_swebench",
        f"SWE-bench Lite localization ({n_str((inp.swe or {}).get('n_instances'))} issues), file and symbol recall at 2k and 4k tokens, \\%. "
        "Each issue is indexed from its own checkout at the base commit.",
        cols,
        [("", rows)],
    )


def tc_llm(inp: Inputs, an: Optional[Dict] = None) -> Optional[Table]:
    present = [(m, s) for m, s in inp.llm.items() if s]
    if not present:
        return None
    naive = ("full_file_grep", "dense_snapshot")

    def pair(summ: Dict, s: str) -> str:
        b = summ["systems"][s]
        return f"{b['det_correct']['mean'] * 100:.1f} / {b['judge_correct']['mean'] * 100:.1f}"

    def naive_best(summ: Dict) -> str:
        d = max(summ["systems"][s]["det_correct"]["mean"] for s in naive if s in summ["systems"])
        j = max(summ["systems"][s]["judge_correct"]["mean"] for s in naive if s in summ["systems"])
        return f"{d * 100:.1f} / {j * 100:.1f}"

    def sig(model: str) -> str:
        a = ((an or {}).get("llm") or {}).get(model) or {}
        got = [k + ("+" if a[key]["diff"] > 0 else "$-$") for k, key in (("det", "chrono_vs_versionrag_det"), ("judge", "chrono_vs_versionrag_judge")) if (a.get(key) or {}).get("significant")]
        return ", ".join(got) if got else "none"

    any_s = present[0][1]
    judge = (any_s.get("judge") or {}).get("model", any_s.get("judge_model"))
    cols = [
        Col("Ours", lambda p: pair(p[1], "chronographrag"), "str", None),
        Col("VersionRAG", lambda p: pair(p[1], "versionrag_flat"), "str", None),
        Col("Naive", lambda p: naive_best(p[1]), "str", None),
        Col("Paired sig.", lambda p: sig(p[0]), "str", None),
    ]
    return Table(
        "c_llm_eval",
        f"End-to-end accuracy with local LLMs, deterministic / judged (\\%), {n_str(any_s.get('n_questions'))} HistoryQA questions per answerer, "
        f"{any_s.get('budget'):,}-token budget, judge {judge}, temperature {any_s.get('temperature'):g}, seed {any_s.get('seed')}. "
        "Ours = ChronoGraphRAG; VersionRAG = VersionRAG (Flat, auto-routed); Naive = best of Full-File Grep and Dense Snapshot per score. "
        "Paired sig.: scores for which the paired bootstrap 95\\% CI of Ours $-$ VersionRAG excludes 0, with the sign of the difference.",
        cols,
        [("", [(m, (m, s)) for m, s in present])],
        first_header="Answerer",
    )


def fc_graph_ablations(inp: Inputs, out: Path) -> Optional[str]:
    """Single-column figure for the report: localization vs coupling recall for VersionRAG (Flat), ChronoGraphRAG
    and its three graph ablations (as-of, answerable, 2k), 95% bootstrap CIs."""
    la, ca = _loc_sections(inp.exp_asof, inp.chr_asof), sec(inp.chr_asof, "coupling")
    groups = [("Version-\nRAG (Flat)", "versionrag", "versionrag_flat"), ("Ours", "chronographrag", "chronographrag"),
              ("w/o dep.\nedges", "chrono_no_deps", "chrono_no_deps"), ("w/o temp.\nedges", "chrono_no_temporal", "chrono_no_temporal"),
              ("w/o hier.\npruning", "chrono_no_hier", "chrono_no_hier")]
    if not all(at(la, g[1]) and at(ca, g[2]) for g in groups):
        return None

    def cis(S, s, m):
        c = ci(at(S, s), m)
        return (c[1], c[2]) if c else (0.0, 0.0)

    fig, ax = plt.subplots(figsize=(3.4, 2.35))
    _bars(ax, [g[0] for g in groups], [
        (f"Localization symbol recall (n={block_n(la)})", PALETTE[0], [mean(at(la, g[1]), "sym_recall") for g in groups], [cis(la, g[1], "sym_recall") for g in groups]),
        (f"Coupling cluster recall (n={block_n(ca)})", PALETTE[1], [mean(at(ca, g[2]), "cluster_recall") for g in groups], [cis(ca, g[2], "cluster_recall") for g in groups]),
    ])
    ax.set_xticklabels([g[0] for g in groups], rotation=0, ha="center", fontsize=5.6)
    ax.tick_params(axis="y", labelsize=6.5)
    ax.set_ylim(0, 100)
    _style(ax, "", "% (as-of, 2k tokens)")
    ax.yaxis.label.set_size(7)
    ax.legend(fontsize=6.3, frameon=False, loc="upper left", ncol=1)
    fig.patch.set_facecolor(SURFACE)
    fig.tight_layout(pad=0.3)
    path = out / "graph_ablations_compact.png"
    fig.savefig(path, dpi=300, facecolor=SURFACE)
    plt.close(fig)
    return path.name


COMPACT_TABLES = [tc_historyqa, tc_loc_cpl, tc_swebench, tc_llm]


def generate_compact(inp: Inputs, tables_dir: Path, analysis: Path, figures_dir: Optional[Path] = None) -> List[str]:
    tables_dir.mkdir(parents=True, exist_ok=True)
    an = json.loads(analysis.read_text(encoding="utf-8")) if analysis.exists() else None
    out = []
    for fn in COMPACT_TABLES:
        t = fn(inp, an)
        if t:
            (tables_dir / f"{t.name}.tex").write_text(t.latex(), encoding="utf-8")
            out.append(f"{t.name}.tex")
    if figures_dir is not None:
        figures_dir.mkdir(parents=True, exist_ok=True)
        name = fc_graph_ablations(inp, figures_dir)
        if name:
            out.append(f"{figures_dir.name}/{name}")
    return out


# ----------------------------------------------------------------------------- figures
def _style(ax, title: str, ylabel: str) -> None:
    ax.set_facecolor(SURFACE)
    ax.set_title(title, fontsize=10, color=INK, loc="left")
    ax.set_ylabel(ylabel, color=INK_2, fontsize=9)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color(GRID)
    ax.tick_params(colors=INK_2, labelsize=8)


def _save(fig, path: Path) -> str:
    fig.patch.set_facecolor(SURFACE)
    fig.tight_layout()
    fig.savefig(path, dpi=220, facecolor=SURFACE)
    plt.close(fig)
    return path.name


def _bars(ax, labels: Sequence[str], series: List[Tuple[str, str, List[Optional[float]], Optional[List[Tuple[float, float]]]]]) -> None:
    """Grouped thin bars with a 2px-equivalent surface gap; series = (name, color, values, ci or None)."""
    k = len(series)
    w = 0.8 / k
    xs = list(range(len(labels)))
    for i, (name, color, vals, cis) in enumerate(series):
        pos = [x - 0.4 + w * (i + 0.5) for x in xs]
        hv = [v if v is not None else 0.0 for v in vals]
        ax.bar(pos, hv, width=w * 0.92, color=color, label=name, edgecolor=SURFACE, linewidth=1.0)
        if cis:
            err = [[max(0.0, v - lo) for v, (lo, _) in zip(hv, cis)], [max(0.0, hi - v) for v, (_, hi) in zip(hv, cis)]]
            ax.errorbar(pos, hv, yerr=err, fmt="none", ecolor=INK_2, elinewidth=0.8, capsize=2)
    ax.set_xticks(xs)
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=7.5)


def f_hqa_budget(inp: Inputs, out: Path) -> Optional[str]:
    hqa = merge_systems(sec(inp.exp_appx, "historyqa"), sec(inp.chr_appx, "historyqa"))
    budgets = [b for b in (500, 1000, 2000, 4000, 8000) if any(str(b) in (hqa.get(s) or {}) for s in hqa)]
    if not hqa or not budgets:
        return None
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for ax, metric, title in ((axes[0], "exact_version", "Exact-version accuracy"), (axes[1], "answer_correct", "Answer correctness")):
        for s in HQA_SYSTEMS:
            if s not in hqa or not all(str(b) in hqa[s] for b in budgets):
                continue
            ys = [mean(hqa[s][str(b)], metric) for b in budgets]
            lo = [ci(hqa[s][str(b)], metric)[1] for b in budgets]
            hi = [ci(hqa[s][str(b)], metric)[2] for b in budgets]
            ax.plot(budgets, ys, color=SYSTEM_COLOR.get(s, INK_2), linewidth=2, marker="o", markersize=5, label=label(s))
            ax.fill_between(budgets, lo, hi, color=SYSTEM_COLOR.get(s, INK_2), alpha=0.10, linewidth=0)
        ax.set_xscale("log")
        ax.set_xticks(budgets)
        ax.set_xticklabels([str(b) for b in budgets])
        ax.set_xlabel("Token budget", color=INK_2, fontsize=9)
        ax.set_ylim(0, 102)
        _style(ax, f"HistoryQA: {title} (n={block_n(hqa)})", "%")
    axes[1].legend(fontsize=7.5, frameon=False, loc="lower right")
    return _save(fig, out / "accuracy_vs_budget.png")


def f_hqa_types(inp: Inputs, out: Path) -> Optional[str]:
    by = dict(sec(inp.exp_appx, "historyqa_by_type"))
    if inp.chr_appx and inp.chr_appx.get("historyqa_by_type_2k"):
        by["chronographrag"] = inp.chr_appx["historyqa_by_type_2k"]
    systems = [s for s in ("full_file_grep", "dense_snapshot", "bm25_only", "versionrag", "chronographrag") if s in by]
    if not systems:
        return None
    qtypes = ["version_at_commit", "param_added_commit", "version_diff", "why_changed"]
    fig, ax = plt.subplots(figsize=(9.5, 4.2))
    _bars(ax, ["Version @ commit", "Param added", "Version diff", "Why changed"],
          [(label(s), SYSTEM_COLOR.get(s, INK_2), [mean(by[s].get(qt), "answer_correct") for qt in qtypes], None) for s in systems])
    ax.set_ylim(0, 105)
    _style(ax, "HistoryQA answer correctness by question type (2k budget)", "%")
    ax.legend(fontsize=7.5, frameon=False, ncol=3)
    return _save(fig, out / "historyqa_by_type.png")


def f_loc_budget(inp: Inputs, out: Path) -> Optional[str]:
    la, ll = _loc_sections(inp.exp_asof, inp.chr_asof), _loc_sections(inp.exp_leak, inp.chr_leak)
    if not la:
        return None
    budgets = [500, 1000, 2000, 4000]
    fig, ax = plt.subplots(figsize=(7.6, 4.3))
    for s in ("full_file_grep", "repo_map_pagerank", "dense_snapshot", "bm25_only", "versionrag", "chronographrag"):
        if s in la and all(str(b) in la[s] for b in budgets):
            ax.plot(budgets, [mean(la[s][str(b)], "sym_recall") for b in budgets], color=SYSTEM_COLOR.get(s, INK_2), linewidth=2, marker="o", markersize=5, label=f"{label(s)} (as-of)")
    for s in ("versionrag", "chronographrag"):
        if s in ll and all(str(b) in ll[s] for b in budgets):
            ax.plot(budgets, [mean(ll[s][str(b)], "sym_recall") for b in budgets], color=SYSTEM_COLOR.get(s, INK_2), linewidth=1.5, linestyle="--", marker="o", markersize=4, label=f"{label(s)} (leaky)")
    ax.set_xscale("log")
    ax.set_xticks(budgets)
    ax.set_xticklabels([str(b) for b in budgets])
    ax.set_xlabel("Token budget", color=INK_2, fontsize=9)
    ax.set_ylim(0, 100)
    _style(ax, f"Localization symbol recall vs. budget (answerable, n={block_n(la)})", "%")
    ax.legend(fontsize=7, frameon=False, loc="upper left")
    return _save(fig, out / "localization_vs_budget.png")


def f_leaky_vs_asof(inp: Inputs, out: Path) -> Optional[str]:
    la, ll = _loc_sections(inp.exp_asof, inp.chr_asof), _loc_sections(inp.exp_leak, inp.chr_leak)
    ca, cl = sec(inp.chr_asof, "coupling"), sec(inp.chr_leak, "coupling")
    if not (la and ll):
        return None
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.4), sharey=True)
    for ax, A, L, metric, title in ((axes[0], la, ll, "sym_recall", f"Localization symbol recall @2k (n={block_n(la)})"),
                                    (axes[1], ca, cl, "cluster_recall", f"Coupling cluster recall @2k (n={block_n(ca)})")):
        systems = [s for s in LOC_SYSTEMS + GRAPH_ABLATIONS if s in A and s in L]
        if not systems:
            continue
        _bars(ax, [label(s) for s in systems], [
            ("Leaky (HEAD)", PALETTE[1], [mean(at(L, s), metric) for s in systems], None),
            ("As-of (before the commit)", PALETTE[0], [mean(at(A, s), metric) for s in systems], None),
        ])
        ax.set_ylim(0, 100)
        _style(ax, title, "%")
    axes[0].legend(fontsize=8, frameon=False, loc="upper left")
    return _save(fig, out / "leaky_vs_asof.png")


def f_graph_ablations(inp: Inputs, out: Path) -> Optional[str]:
    la, ca = _loc_sections(inp.exp_asof, inp.chr_asof), sec(inp.chr_asof, "coupling")
    systems = ["chronographrag"] + GRAPH_ABLATIONS
    if not all(s in la for s in systems):
        return None
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    def cis(S, s, m):
        c = ci(at(S, s), m)
        return (c[1], c[2]) if c else (0.0, 0.0)
    _bars(axes[0], [label(s) for s in systems], [
        ("Symbol recall", PALETTE[0], [mean(at(la, s), "sym_recall") for s in systems], [cis(la, s, "sym_recall") for s in systems]),
        ("File recall", PALETTE[2], [mean(at(la, s), "file_recall") for s in systems], [cis(la, s, "file_recall") for s in systems]),
    ])
    axes[0].set_ylim(0, 105)
    _style(axes[0], f"Localization, as-of @2k (n={block_n(la)})", "%")
    axes[0].legend(fontsize=8, frameon=False)
    if all(s in ca for s in systems):
        _bars(axes[1], [label(s) for s in systems], [
            ("Cluster recall", PALETTE[0], [mean(at(ca, s), "cluster_recall") for s in systems], [cis(ca, s, "cluster_recall") for s in systems]),
            ("Full-cluster hit", PALETTE[2], [mean(at(ca, s), "full_cluster_hit") for s in systems], [cis(ca, s, "full_cluster_hit") for s in systems]),
        ])
        axes[1].set_ylim(0, 105)
        _style(axes[1], f"Coupling, as-of @2k (n={block_n(ca)})", "%")
        axes[1].legend(fontsize=8, frameon=False)
    return _save(fig, out / "graph_ablations.png")


def f_core_ablations(inp: Inputs, out: Path) -> Optional[str]:
    hqa = sec(inp.exp_appx, "historyqa")
    la = _loc_sections(inp.exp_asof, inp.chr_asof)
    systems = [s for s in ["versionrag"] + CORE_ABLATIONS if s in hqa]
    if not systems:
        return None
    fig, ax = plt.subplots(figsize=(9.5, 4.2))
    _bars(ax, [label(s) for s in systems], [
        ("HistoryQA exact-version", PALETTE[0], [mean(at(hqa, s), "exact_version") for s in systems], None),
        ("HistoryQA answer", PALETTE[2], [mean(at(hqa, s), "answer_correct") for s in systems], None),
        ("Localization recall (as-of)", PALETTE[3], [mean(at(la, s), "sym_recall") for s in systems], None),
    ])
    ax.set_ylim(0, 105)
    _style(ax, f"Core ablations @2k (HistoryQA n={block_n(hqa)}, localization n={block_n(la)})", "%")
    ax.legend(fontsize=8, frameon=False)
    return _save(fig, out / "ablations.png")


def f_coupling_swe(inp: Inputs, out: Path) -> Optional[str]:
    ca, ss = sec(inp.chr_asof, "coupling"), sec(inp.swe, "systems")
    if not ca and not ss:
        return None
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.4))
    if ca:
        systems = [s for s in CPL_SYSTEMS if s in ca]
        _bars(axes[0], [label(s) for s in systems], [
            ("@ 2,000 tokens", PALETTE[0], [mean(at(ca, s), "cluster_recall") for s in systems], None),
            ("@ 4,000 tokens", PALETTE[2], [mean(at(ca, s, "4000"), "cluster_recall") for s in systems], None),
        ])
        axes[0].set_ylim(0, 100)
        _style(axes[0], f"Coupling cluster recall, as-of (n={block_n(ca)})", "%")
        axes[0].legend(fontsize=8, frameon=False)
    if ss:
        systems = list(ss)
        _bars(axes[1], [label(s) for s in systems], [
            ("File recall @2k", PALETTE[0], [mean(at(ss, s), "file_recall") for s in systems], None),
            ("Symbol recall @2k", PALETTE[2], [mean(at(ss, s), "sym_recall") for s in systems], None),
        ])
        axes[1].set_ylim(0, 100)
        _style(axes[1], f"SWE-bench Lite localization (n={(inp.swe or {}).get('n_instances')})", "%")
        axes[1].legend(fontsize=8, frameon=False)
    return _save(fig, out / "coupling_and_swebench.png")


def f_llm(inp: Inputs, out: Path) -> Optional[str]:
    present = [(m, s) for m, s in inp.llm.items() if s]
    if not present:
        return None
    fig, axes = plt.subplots(1, len(present), figsize=(3.6 * len(present), 4.2), sharey=True, squeeze=False)
    for ax, (model, summ) in zip(axes[0], present):
        systems = [s for s in LLM_SYSTEMS if s in summ["systems"]]
        series = []
        for name, metric, color in (("Deterministic", "det_correct", PALETTE[0]), ("LLM judge", "judge_correct", PALETTE[2])):
            vals = [mean(summ["systems"][s], metric) for s in systems]
            cis = [(ci(summ["systems"][s], metric)[1], ci(summ["systems"][s], metric)[2]) for s in systems]
            series.append((name, color, vals, cis))
        _bars(ax, [label(s, "llm") for s in systems], series)
        ax.set_ylim(0, 105)
        _style(ax, f"{model} (n={summ.get('n_questions')})", "%")
    axes[0][0].legend(fontsize=8, frameon=False, loc="upper left")
    return _save(fig, out / "llm_eval.png")


# ----------------------------------------------------------------------------- main
MAIN_TABLES = [t_index, t_historyqa, t_historyqa_budgets, t_localization, t_coupling, t_leaky_vs_asof, t_swebench, t_llm, t_hot_cache]
FIGURES = [f_hqa_budget, f_hqa_types, f_loc_budget, f_leaky_vs_asof, f_graph_ablations, f_core_ablations, f_coupling_swe, f_llm]


def generate(inp: Inputs, tables_dir: Path, figures_dir: Path, markdown: Path) -> Dict[str, List[str]]:
    tables_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)
    written: Dict[str, List[str]] = {"tables": [], "figures": [], "skipped": []}
    main_tabs, appx_tabs = [], []
    for fn in MAIN_TABLES:
        t = fn(inp)
        (main_tabs.append(t) if t else written["skipped"].append(fn.__name__))
    appx_tabs = t_appendix(inp)
    for t in main_tabs + appx_tabs:
        p = tables_dir / f"{t.name}.tex"
        p.write_text(t.latex(), encoding="utf-8")
        written["tables"].append(p.name)
    for fn in FIGURES:
        name = fn(inp, figures_dir)
        (written["figures"].append(name) if name else written["skipped"].append(fn.__name__))

    md = ["# ChronoGraphRAG results", "", "Auto-generated by `src/eval/generate_figures_and_tables.py`; do not edit by hand.", "",
          "Primary Localization/Coupling numbers use the **as-of** setting on the **answerable** subset; the leaky setting on the same questions is shown alongside. "
          "Appendix tables compare with the authors' archived outputs (" + ORIG + ") and the original protocol rerun on the fixed index.", "", "## Main tables", ""]
    md += [t.markdown() for t in main_tabs]
    md += ["## Appendix", ""] + [t.markdown() for t in appx_tabs]
    md += ["## Figures", ""] + [f"![{f}]({Path(figures_dir).name}/{f})" for f in written["figures"]]
    md += ["", "## Inputs", "", "Found:"] + [f"- `{p}`" for p in inp.found] + ["", "Missing (corresponding output skipped):"] + [f"- `{p}`" for p in inp.missing]
    markdown.write_text("\n".join(md) + "\n", encoding="utf-8")
    return written


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate figures, LaTeX tables and RESULTS.md")
    ap.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    ap.add_argument("--archive-dir", type=Path, default=None, help="default: <results-dir>/archive_original")
    ap.add_argument("--tables-dir", type=Path, default=PAPER_DIR / "tables")
    ap.add_argument("--figures-dir", type=Path, default=FIGURES_DIR)
    ap.add_argument("--markdown", type=Path, default=None, help="default: <results-dir>/RESULTS.md")
    ap.add_argument("--index-v1", type=Path, default=INDEX_DIR)
    ap.add_argument("--index-v0", type=Path, default=DATA_DIR / "index_v0")
    ap.add_argument("--bench-v1", type=Path, default=BENCHMARK_DIR)
    ap.add_argument("--bench-v0", type=Path, default=DATA_DIR / "benchmarks_v0")
    ap.add_argument("--paper", action="store_true", help="only write the compact report tables (default dir report/tables_compact)")
    args = ap.parse_args()
    ensure_dirs()
    inp = Inputs(args.results_dir, args.archive_dir or args.results_dir / "archive_original", args.index_v1, args.index_v0, args.bench_v1, args.bench_v0)
    if args.paper:
        tdir = args.tables_dir if args.tables_dir != PAPER_DIR / "tables" else PAPER_DIR.parent / "report" / "tables_compact"
        fdir = args.figures_dir if args.figures_dir != FIGURES_DIR else PAPER_DIR.parent / "report" / "figures_compact"
        names = generate_compact(inp, tdir, args.results_dir / "phase2_analysis.json", fdir)
        print(f"compact tables ({len(names)}) -> {tdir}: {', '.join(names)}")
        return
    w = generate(inp, args.tables_dir, args.figures_dir, args.markdown or args.results_dir / "RESULTS.md")
    print(f"tables ({len(w['tables'])}): {', '.join(w['tables'])}")
    print(f"figures ({len(w['figures'])}): {', '.join(w['figures'])}")
    print(f"skipped: {', '.join(w['skipped']) or 'none'}")
    print(f"missing inputs: {len(inp.missing)}")


if __name__ == "__main__":
    main()
