"""Generate Transformer-inspired systems architecture diagram for ChronoGraphRAG.

Features strictly straight orthogonal (90-degree) connectors, compact modular blocks
with embedded technical vector glyphs (Git DAG, AST tree, 3D SQLite cylinders,
embedding vectors, sparse histogram, 4D mini-graph, LRU matrix, diversity bars,
budget meter, and neural/MCP chip), and muted academic print tones.
"""

from __future__ import annotations

from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import Ellipse, FancyBboxPatch, Polygon, Rectangle

from src.config import FIGURES_DIR, ensure_dirs


FIG_W, FIG_H = 16.5, 9.2
ASPECT = FIG_W / FIG_H  # Compensate so circles render as true geometric circles

# Muted academic systems palette (inspired by Vaswani et al. / USENIX print style)
BG = "#FFFFFF"
INK = "#111827"
MUTED_INK = "#374151"
ARROW_DARK = "#1F2937"
ARROW_CACHE = "#2E6F5E"
ARROW_GRAPH = "#9A4421"
ARROW_WT = "#8B5E1A"


def true_circle(ax, cx: float, cy: float, r_x: float, **kwargs) -> None:
    """Draw an aspect-corrected true geometric circle."""
    ax.add_patch(Ellipse((cx, cy), width=2 * r_x, height=2 * r_x * ASPECT, **kwargs))


def ortho_arrow(
    ax,
    pts: list[tuple[float, float]],
    color: str = ARROW_DARK,
    lw: float = 2.0,
    dashed: bool = False,
    head_len: float = 0.010,
    head_w: float = 0.0065,
    dot_start: bool = False,
) -> None:
    """Draw a strictly straight/90-degree orthogonal line ending in a sharp crisp triangle."""
    ls = (0, (5, 3)) if dashed else "-"
    if dot_start:
        true_circle(ax, pts[0][0], pts[0][1], 0.0036, facecolor=color, edgecolor="white", lw=0.8, zorder=10)

    x_prev, y_prev = pts[-2]
    x_end, y_end = pts[-1]
    dx = x_end - x_prev
    dy = y_end - y_prev
    seg_len = (dx * dx + dy * dy) ** 0.5
    ux = dx / seg_len if seg_len > 1e-9 else 0.0
    uy = dy / seg_len if seg_len > 1e-9 else 0.0
    x_base = x_end - ux * head_len
    y_base = y_end - uy * head_len

    xs = [p[0] for p in pts[:-1]] + [x_base]
    ys = [p[1] for p in pts[:-1]] + [y_base]
    ax.plot(xs, ys, color=color, linewidth=lw, linestyle=ls, solid_capstyle="butt", solid_joinstyle="miter", zorder=8)

    # Aspect-corrected perpendicular width for crisp uniform arrowhead
    px = -uy * head_w
    py = ux * head_w * ASPECT
    tri = Polygon(
        [(x_end, y_end), (x_base + px, y_base + py), (x_base - px, y_base - py)],
        closed=True,
        facecolor=color,
        edgecolor=color,
        lw=0.5,
        zorder=9,
    )
    ax.add_patch(tri)


def draw_module(
    ax,
    x: float,
    y: float,
    w: float,
    h: float,
    fc: str,
    ec: str,
    hatch: str = "..",
    hatch_ec: str = "#CBD5E1",
    lw: float = 1.6,
    r: float = 0.008,
) -> None:
    """Draw a compact Vaswani-style operation block with subtle paper texture and crisp border."""
    ax.add_patch(
        FancyBboxPatch(
            (x + 0.003, y - 0.004), w, h,
            boxstyle=f"round,pad=0.0,rounding_size={r}",
            facecolor="#0F172A", edgecolor="none", alpha=0.07, zorder=2,
        )
    )
    ax.add_patch(
        FancyBboxPatch(
            (x, y), w, h,
            boxstyle=f"round,pad=0.0,rounding_size={r}",
            facecolor=fc, edgecolor=ec, linewidth=lw, zorder=3,
        )
    )
    if hatch:
        ax.add_patch(
            FancyBboxPatch(
                (x + 0.002, y + 0.002), w - 0.004, h - 0.004,
                boxstyle=f"round,pad=0.0,rounding_size={r}",
                facecolor="none", edgecolor=hatch_ec, hatch=hatch, linewidth=0.0, alpha=0.35, zorder=4,
            )
        )


def draw_cylinder(ax, cx: float, cy: float, w: float, h: float, fc: str, ec: str, label: str = "") -> None:
    """Draw a crisp 3D database cylinder glyph."""
    ry = h * 0.22
    ax.add_patch(Rectangle((cx - w / 2, cy - h / 2 + ry / 2), w, h - ry, facecolor=fc, edgecolor=ec, lw=1.3, zorder=6))
    ax.add_patch(Ellipse((cx, cy - h / 2 + ry / 2), w, ry, facecolor=fc, edgecolor=ec, lw=1.3, zorder=5))
    ax.plot([cx - w / 2 + 0.001, cx + w / 2 - 0.001], [cy - h / 2 + ry / 2, cy - h / 2 + ry / 2], color=fc, lw=2.0, zorder=6)
    ax.add_patch(Ellipse((cx, cy + h / 2 - ry / 2), w, ry, facecolor="#FFFFFF", edgecolor=ec, lw=1.3, zorder=7))
    ax.add_patch(Ellipse((cx, cy + h / 2 - ry / 2), w * 0.94, ry * 0.86, facecolor=fc, edgecolor="none", alpha=0.55, zorder=7))
    if label:
        ax.text(cx, cy - ry * 0.25, label, ha="center", va="center", fontsize=8.8, fontweight="bold", color=INK, zorder=8)


def draw_git_dag_glyph(ax, x0: float, y0: float, w: float, h: float) -> None:
    """Tiny git commit DAG nodes + branch line glyph."""
    cy = y0 + h * 0.56
    xs = [x0 + w * t for t in (0.12, 0.36, 0.62, 0.86)]
    ax.plot([xs[0], xs[-1]], [cy, cy], color="#334155", lw=1.6, zorder=6)
    ax.plot([xs[1], xs[1] + 0.007, xs[2] - 0.007, xs[2]], [cy, cy - h * 0.28, cy - h * 0.28, cy], color="#9A4421", lw=1.3, zorder=6)
    for idx, cx in enumerate(xs):
        col = "#9A4421" if idx == len(xs) - 1 else "#1E3A5F"
        true_circle(ax, cx, cy, 0.0046, facecolor=col, edgecolor="white", lw=0.9, zorder=7)
    true_circle(ax, (xs[1] + xs[2]) / 2, cy - h * 0.28, 0.0038, facecolor="#D97706", edgecolor="white", lw=0.8, zorder=7)


def draw_ast_tree_glyph(ax, cx: float, cy: float, w: float, h: float) -> None:
    """Tiny AST tree (Module -> Class / Def) glyph."""
    top = (cx, cy + h * 0.34)
    l1 = (cx - w * 0.32, cy)
    r1 = (cx + w * 0.32, cy)
    l2 = (cx - w * 0.44, cy - h * 0.34)
    l3 = (cx - w * 0.16, cy - h * 0.34)
    for a, b in [(top, l1), (top, r1), (l1, l2), (l1, l3)]:
        ax.plot([a[0], b[0]], [a[1], b[1]], color="#334155", lw=1.3, zorder=6)
    for pt, col in [(top, "#1E3A5F"), (l1, "#2E6F5E"), (r1, "#2E6F5E"), (l2, "#9A4421"), (l3, "#9A4421")]:
        ax.add_patch(Rectangle((pt[0] - 0.0045, pt[1] - 0.0045 * ASPECT), 0.009, 0.009 * ASPECT, facecolor=col, edgecolor="white", lw=0.7, zorder=7))


def draw_vector_and_bm25_glyphs(ax, x_v: float, x_b: float, cy: float) -> None:
    """Vector strip for FAISS and sparse term bars for BM25."""
    shades = ["#1E3A5F", "#4B749F", "#93B0CC", "#2C5282", "#6388AC"]
    bw = 0.0070
    for i, c in enumerate(shades):
        ax.add_patch(Rectangle((x_v + i * bw, cy - 0.011), bw - 0.001, 0.022, facecolor=c, edgecolor="white", lw=0.5, zorder=7))
    heights = [0.008, 0.022, 0.012, 0.026, 0.009]
    for i, hh in enumerate(heights):
        ax.add_patch(Rectangle((x_b + i * bw, cy - 0.012), bw - 0.0015, hh, facecolor="#334155", edgecolor="none", zorder=7))


def draw_4axis_graph_glyph(ax, cx: float, cy: float, w: float, h: float) -> None:
    """Mini 4-node code graph (hierarchy, call, evolve, co-change edges)."""
    pts = [
        (cx - w * 0.28, cy + h * 0.25),
        (cx + w * 0.28, cy + h * 0.25),
        (cx - w * 0.28, cy - h * 0.25),
        (cx + w * 0.28, cy - h * 0.25),
    ]
    edges = [
        (0, 1, "#1E3A5F", "-"),
        (0, 2, "#2E6F5E", "-"),
        (1, 3, "#9A4421", "-"),
        (2, 3, "#6D4C6E", "--"),
        (0, 3, "#B45309", ":"),
    ]
    for i, j, col, ls in edges:
        ax.plot([pts[i][0], pts[j][0]], [pts[i][1], pts[j][1]], color=col, lw=1.4, linestyle=ls, zorder=6)
    for idx, (px, py) in enumerate(pts):
        col = "#9A4421" if idx == 3 else "#1E3A5F"
        true_circle(ax, px, py, 0.0046, facecolor=col, edgecolor="white", lw=0.8, zorder=7)


def draw_diff_sheet_glyph(ax, cx: float, cy: float, w: float, h: float) -> None:
    """Miniature uncommitted code diff sheet with +/- lines."""
    x, y = cx - w / 2, cy - h / 2
    ax.add_patch(Rectangle((x, y), w, h, facecolor="#FFFFFF", edgecolor="#64748B", lw=1.0, zorder=6))
    cols = ["#CBD5E1", "#DC2626", "#16A34A", "#16A34A", "#CBD5E1"]
    for i, col in enumerate(cols):
        ly = y + h * (0.80 - i * 0.16)
        ax.plot([x + w * 0.14, x + w * 0.86], [ly, ly], color=col, lw=1.8, zorder=7)


def draw_bar_decay_glyph(ax, cx: float, cy: float, w: float, h: float) -> None:
    """Decaying diversity bar visual (0.72x decay after chunk 2)."""
    bars = [(1.0, "#343A5E"), (0.95, "#343A5E"), (0.68, "#8B5E1A"), (0.49, "#94A3B8"), (0.35, "#94A3B8")]
    bw = w / len(bars)
    for i, (scale, col) in enumerate(bars):
        bx = cx - w / 2 + i * bw + 0.001
        bh = h * scale
        ax.add_patch(Rectangle((bx, cy - h / 2), bw - 0.0025, bh, facecolor=col, edgecolor="none", zorder=7))


def draw_chip_glyph(ax, cx: float, cy: float, r_x: float) -> None:
    """Crisp processor chip icon for Local 4B SLM."""
    w, h = 2 * r_x, 2 * r_x * ASPECT
    ax.add_patch(Rectangle((cx - w / 2, cy - h / 2), w, h, facecolor="#1E293B", edgecolor="#9A4421", lw=1.5, zorder=7))
    ax.add_patch(Rectangle((cx - w * 0.25, cy - h * 0.25), w * 0.5, h * 0.5, facecolor="#D97706", edgecolor="white", lw=0.6, zorder=8))
    for k in (-0.3, 0.0, 0.3):
        ox, oy = w * k, h * k
        ax.plot([cx + ox, cx + ox], [cy + h / 2, cy + h * 0.72], color="#334155", lw=1.2, zorder=6)
        ax.plot([cx + ox, cx + ox], [cy - h / 2, cy - h * 0.72], color="#334155", lw=1.2, zorder=6)
        ax.plot([cx + w / 2, cx + w * 0.72], [cy + oy, cy + oy], color="#334155", lw=1.2, zorder=6)
        ax.plot([cx - w / 2, cx - w * 0.72], [cy + oy, cy + oy], color="#334155", lw=1.2, zorder=6)


def draw_op_circle(ax, cx: float, cy: float, symbol: str, fc: str = "#FFFBEB", ec: str = "#9A4421") -> None:
    """Transformer-style true geometric circular operator node (Add & Norm / RRF)."""
    true_circle(ax, cx, cy, 0.014, facecolor=fc, edgecolor=ec, lw=1.8, zorder=9)
    ax.text(cx, cy, symbol, ha="center", va="center", fontsize=14.0, fontweight="bold", color=INK, zorder=10)


def main() -> None:
    ensure_dirs()
    fig, ax = plt.subplots(figsize=(FIG_W, FIG_H))
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # =========================================================================
    # ENCLOSING STAGE PLATES (Attention-Is-All-You-Need clean grouped containers)
    # =========================================================================
    plates = [
        (0.012, 0.055, 0.285, 0.875, "Incremental Git & 4-Axis Graph Indexer", "#F4F6F9", "#8A98AA"),
        (0.322, 0.055, 0.285, 0.875, "Hot-Chunk Cache & Dual-State Isolation", "#F3F7F5", "#7B9B8B"),
        (0.632, 0.055, 0.195, 0.875, "2-Stage Loc & Budget Stack", "#F6F5F9", "#8B8EA8"),
        (0.848, 0.055, 0.140, 0.875, "Agent MCP & SLM", "#F7F4F0", "#9E8772"),
    ]
    for idx, (x, y, w, h, lbl, pfc, pec) in enumerate(plates):
        ax.add_patch(
            FancyBboxPatch(
                (x, y), w, h,
                boxstyle="round,pad=0.0,rounding_size=0.016",
                facecolor=pfc, edgecolor=pec, linewidth=1.3, zorder=1,
            )
        )
        # Left-align last plate title slightly so Cache Hit rail drops cleanly down on right side
        lx = x + 0.010 if idx == 3 else x + w / 2
        ha = "left" if idx == 3 else "center"
        ax.text(lx, y + h - 0.018, lbl, ha=ha, va="top", fontsize=10.8, fontweight="bold", color=INK, zorder=2)

    # =========================================================================
    # COLUMN 1: INCREMENTAL GIT -> AST -> SHA-256 DEDUP -> HYBRID + 4D GRAPH
    # =========================================================================
    draw_module(ax, 0.026, 0.080, 0.256, 0.100, "#EDF2F7", "#1E3A5F", hatch="..")
    draw_git_dag_glyph(ax, 0.034, 0.095, 0.072, 0.070)
    ax.text(0.192, 0.145, "Git History Reader", ha="center", va="center", fontsize=11.8, fontweight="bold", color=INK, zorder=8)
    ax.text(0.192, 0.108, "cat-file --batch (c0 -> HEAD)", ha="center", va="center", fontsize=9.8, color=MUTED_INK, zorder=8)

    draw_module(ax, 0.026, 0.220, 0.256, 0.105, "#EBF4F0", "#2E6F5E", hatch="//")
    draw_ast_tree_glyph(ax, 0.066, 0.272, 0.056, 0.066)
    ax.text(0.190, 0.292, "tree-sitter AST Chunking", ha="center", va="center", fontsize=11.8, fontweight="bold", color=INK, zorder=8)
    ax.text(0.190, 0.252, "Module / Class / Method / Def spans", ha="center", va="center", fontsize=9.8, color=MUTED_INK, zorder=8)

    draw_module(ax, 0.026, 0.365, 0.256, 0.090, "#FDF3E7", "#9A4421", hatch="..")
    ax.text(0.154, 0.425, "SHA-256 Content Deduplicator", ha="center", va="center", fontsize=11.8, fontweight="bold", color=INK, zorder=8)
    ax.text(0.154, 0.388, "14,824 AST spans -> 8,933 unique (-39.7%)", ha="center", va="center", fontsize=9.8, color=MUTED_INK, zorder=8)

    draw_module(ax, 0.026, 0.510, 0.125, 0.170, "#EBF0F7", "#1E3A5F", hatch="..")
    ax.text(0.0885, 0.650, "Hybrid Vectors", ha="center", va="center", fontsize=11.2, fontweight="bold", color=INK, zorder=8)
    draw_vector_and_bm25_glyphs(ax, 0.039, 0.098, 0.602)
    ax.text(0.0885, 0.558, "FAISS (jina-code)\n+ BM25Okapi", ha="center", va="center", fontsize=9.6, color=MUTED_INK, linespacing=1.25, zorder=8)

    draw_cylinder(ax, 0.0885, 0.790, 0.112, 0.105, "#E6EEF6", "#1E3A5F", label="SQLite Lineage\nEVOLVES/RENAMED")

    draw_module(ax, 0.162, 0.510, 0.120, 0.330, "#FAF0EA", "#9A4421", hatch="xx", hatch_ec="#DFC5B5")
    ax.text(0.222, 0.812, "4-Axis Graph", ha="center", va="center", fontsize=11.5, fontweight="bold", color=INK, zorder=8)
    draw_4axis_graph_glyph(ax, 0.222, 0.720, 0.086, 0.082)
    ax.text(
        0.222, 0.595,
        "D1-D2 HIER\n+ PageRank\nD3 CALLS / IMP\nD4 EVOLVES +\nCO_CHANGED",
        ha="center", va="center", fontsize=9.6, linespacing=1.30, color=MUTED_INK, zorder=8,
    )

    ortho_arrow(ax, [(0.154, 0.180), (0.154, 0.220)])
    ortho_arrow(ax, [(0.154, 0.325), (0.154, 0.365)])
    ortho_arrow(ax, [(0.0885, 0.455), (0.0885, 0.510)], dot_start=True)
    ortho_arrow(ax, [(0.222, 0.455), (0.222, 0.510)], color=ARROW_GRAPH, dot_start=True)
    ortho_arrow(ax, [(0.0885, 0.680), (0.0885, 0.732)])

    # =========================================================================
    # COLUMN 2: WORKING TREE -> ISOLATION GATE -> DUAL ROUTER & HOT CACHE
    # =========================================================================
    draw_module(ax, 0.338, 0.080, 0.252, 0.110, "#FDF8EC", "#8B5E1A", hatch="..")
    draw_diff_sheet_glyph(ax, 0.372, 0.135, 0.040, 0.068)
    ax.text(0.486, 0.155, "Live Working Tree", ha="center", va="center", fontsize=11.8, fontweight="bold", color=INK, zorder=8)
    ax.text(0.486, 0.112, "git status --porcelain diffs", ha="center", va="center", fontsize=9.8, color=MUTED_INK, zorder=8)

    draw_cylinder(ax, 0.464, 0.295, 0.214, 0.100, "#EBF5F0", "#2E6F5E", label="working_overlay Table (SQLite)\nZero History Pollution")
    ax.plot([0.310, 0.310], [0.075, 0.460], color="#B91C1C", lw=2.2, linestyle=(0, (6, 3)), zorder=9)
    ax.text(0.310, 0.265, "MUTABILITY ISOLATION", rotation=90, ha="center", va="center", fontsize=8.4, fontweight="bold", color="#991B1B",
            bbox=dict(boxstyle="round,pad=0.16", facecolor="#FEF2F2", edgecolor="#DC2626", lw=0.8), zorder=10)

    draw_module(ax, 0.338, 0.440, 0.252, 0.155, "#F9EFE4", "#9A4421", hatch="//", hatch_ec="#E3CCB4")
    ax.text(0.464, 0.565, "Dual-State Query Router", ha="center", va="center", fontsize=12.0, fontweight="bold", color=INK, zorder=8)
    ax.text(
        0.464, 0.495,
        "CURRENT | HISTORICAL | DIFF\nWORKING_TREE | PRIOR Lineage\n+ Regex param hints",
        ha="center", va="center", fontsize=9.8, linespacing=1.30, color=MUTED_INK, zorder=8,
    )

    draw_module(ax, 0.338, 0.660, 0.252, 0.210, "#E8F3EE", "#2E6F5E", hatch="..")
    ax.text(0.464, 0.842, "Two-Tier Hot-Chunk Cache", ha="center", va="center", fontsize=11.8, fontweight="bold", color=INK, zorder=8)
    for r_i in range(3):
        for c_i in range(4):
            hit = (r_i + c_i) % 2 == 0
            ax.add_patch(Rectangle((0.356 + c_i * 0.017, 0.720 + r_i * 0.022), 0.014, 0.018,
                                   facecolor="#2E6F5E" if hit else "#CBD5E1", edgecolor="white", lw=0.7, zorder=7))
    ax.text(0.391, 0.692, "Tier-1 LRU", ha="center", va="center", fontsize=8.8, fontweight="bold", color="#1E4635", zorder=8)
    draw_cylinder(ax, 0.520, 0.750, 0.098, 0.085, "#D9ECE2", "#2E6F5E", label="Tier-2\n47.8x | 87.9%")

    ortho_arrow(ax, [(0.464, 0.190), (0.464, 0.242)], color=ARROW_WT)
    ortho_arrow(ax, [(0.464, 0.348), (0.464, 0.440)], color=ARROW_WT)
    ortho_arrow(ax, [(0.464, 0.660), (0.464, 0.595)], color=ARROW_CACHE)
    ax.text(0.432, 0.628, "Miss", ha="right", va="center", fontsize=9.2, fontweight="bold", color=INK, zorder=9)

    # Hybrid Vectors -> Router routed cleanly under 4-Axis Graph through open gutter y=0.482 (no box crossing!)
    ortho_arrow(ax, [(0.125, 0.510), (0.125, 0.482), (0.338, 0.482)], color="#1E3A5F", dot_start=True)

    # =========================================================================
    # COLUMN 3: TRANSFORMER-STYLE VERTICAL COMPUTATION STACK
    # =========================================================================
    draw_op_circle(ax, 0.730, 0.130, "⊕", fc="#FEF3C7", ec="#9A4421")
    ax.text(0.730, 0.080, "RRF Fusion", ha="center", va="center", fontsize=9.8, fontweight="bold", color=INK, zorder=8)

    # Router -> RRF
    ortho_arrow(ax, [(0.590, 0.480), (0.618, 0.480), (0.618, 0.130), (0.715, 0.130)], color=ARROW_DARK, dot_start=True)
    # 4-Axis Graph -> RRF exits cleanly from right edge x=0.282, y=0.560 down x=0.292 & along bottom y=0.024 gutter!
    ortho_arrow(ax, [(0.282, 0.560), (0.292, 0.560), (0.292, 0.024), (0.730, 0.024), (0.730, 0.104)], color=ARROW_GRAPH, dot_start=True)
    ax.text(0.505, 0.024, "4D Graph Signals (CALLS, EVOLVES, CO_CHANGED, PageRank)", ha="center", va="center", fontsize=9.4, fontweight="bold", color=ARROW_GRAPH,
            bbox=dict(boxstyle="round,pad=0.18", facecolor="#FFFFFF", edgecolor=ARROW_GRAPH, lw=0.9), zorder=10)

    draw_module(ax, 0.648, 0.220, 0.165, 0.135, "#EEF0F8", "#343A5E", hatch="..")
    ax.text(0.7305, 0.328, "Stage 1: File Scoring", ha="center", va="center", fontsize=11.2, fontweight="bold", color=INK, zorder=8)
    ax.text(0.7305, 0.265, "Top-k RRF + Module PR\n+ 1-hop IMPORTS prior", ha="center", va="center", fontsize=9.6, linespacing=1.25, color=MUTED_INK, zorder=8)

    draw_module(ax, 0.648, 0.415, 0.165, 0.175, "#ECEFF9", "#343A5E", hatch="//")
    ax.text(0.7305, 0.562, "Stage 2: 4D Expansion", ha="center", va="center", fontsize=11.2, fontweight="bold", color=INK, zorder=8)
    draw_bar_decay_glyph(ax, 0.7305, 0.502, 0.085, 0.045)
    ax.text(0.7305, 0.445, "0.72x Diversity Decay\n+ 1-hop D3-D4 Neighbors", ha="center", va="center", fontsize=9.5, linespacing=1.25, color=MUTED_INK, zorder=8)

    draw_module(ax, 0.648, 0.655, 0.165, 0.195, "#F5EEF4", "#523650", hatch="..")
    ax.text(0.7305, 0.822, "Token Budget Packer", ha="center", va="center", fontsize=11.2, fontweight="bold", color=INK, zorder=8)
    ax.add_patch(Rectangle((0.664, 0.768), 0.132, 0.018, facecolor="#E5E7EB", edgecolor="#523650", lw=1.0, zorder=6))
    ax.add_patch(Rectangle((0.664, 0.768), 0.108, 0.018, facecolor="#523650", edgecolor="none", zorder=7))
    ax.text(0.7305, 0.750, "cl100k_base <= 2,000 tok", ha="center", va="center", fontsize=8.8, fontweight="bold", color="#523650", zorder=8)
    ax.text(0.7305, 0.695, "Unified Diffs + +/-3 Lines\nPrune Class > 220 tok", ha="center", va="center", fontsize=9.5, linespacing=1.25, color=MUTED_INK, zorder=8)

    ortho_arrow(ax, [(0.7305, 0.155), (0.7305, 0.220)])
    ortho_arrow(ax, [(0.7305, 0.355), (0.7305, 0.415)])
    ortho_arrow(ax, [(0.7305, 0.590), (0.7305, 0.655)])

    # =========================================================================
    # COLUMN 4: 6-TOOL MCP INTERFACE -> LOCAL 4B SLM CHIP
    # =========================================================================
    draw_module(ax, 0.858, 0.515, 0.120, 0.345, "#F9F7F4", "#3D2B1F", hatch="..")
    ax.text(0.918, 0.835, "6-Tool MCP Server", ha="center", va="center", fontsize=11.0, fontweight="bold", color=INK, zorder=8)
    tools = ["repo_outline", "search", "graph_neighborhood", "impact_analysis", "symbol_history", "session_stats"]
    for idx, tname in enumerate(tools):
        ty = 0.772 - idx * 0.044
        ax.add_patch(FancyBboxPatch((0.865, ty), 0.106, 0.033, boxstyle="round,pad=0.0,rounding_size=0.005",
                                    facecolor="#1E293B", edgecolor="#64748B", lw=0.9, zorder=7))
        ax.text(0.918, ty + 0.0165, tname, ha="center", va="center", fontsize=8.3, fontweight="bold", color="#F8FAFC", zorder=8)

    draw_module(ax, 0.858, 0.140, 0.120, 0.265, "#FAF3EC", "#9A4421", hatch="//")
    draw_chip_glyph(ax, 0.918, 0.320, 0.014)
    ax.text(0.918, 0.235, "Local 4B SLM", ha="center", va="center", fontsize=11.2, fontweight="bold", color=INK, zorder=8)
    ax.text(0.918, 0.180, "Gemma 4 E4B\nGemma 3 / Qwen 3", ha="center", va="center", fontsize=9.4, linespacing=1.25, color=MUTED_INK, zorder=8)

    ortho_arrow(ax, [(0.813, 0.740), (0.858, 0.740)], color="#523650", dot_start=True)
    ortho_arrow(ax, [(0.918, 0.515), (0.918, 0.405)], color=ARROW_DARK)

    # Top Express Cache Hit Bypass Rail (drops cleanly at x=0.966 to avoid left-aligned Stage D label!)
    ortho_arrow(
        ax,
        [(0.590, 0.775), (0.616, 0.775), (0.616, 0.964), (0.966, 0.964), (0.966, 0.860)],
        color=ARROW_CACHE,
        lw=2.1,
        dashed=True,
        dot_start=True,
    )
    ax.text(0.790, 0.964, "Warm Cache Hit (~40 ms)", ha="center", va="center", fontsize=10.0, fontweight="bold", color=ARROW_CACHE,
            bbox=dict(boxstyle="round,pad=0.20", facecolor="#FFFFFF", edgecolor=ARROW_CACHE, lw=1.0), zorder=10)

    ax.text(0.305, 0.964, "Agent Query q + Budget B", ha="right", va="center", fontsize=10.2, fontweight="bold", color=INK,
            bbox=dict(boxstyle="round,pad=0.20", facecolor="#F8FAFC", edgecolor="#334155", lw=1.0), zorder=10)
    ortho_arrow(ax, [(0.309, 0.964), (0.464, 0.964), (0.464, 0.870)], color="#334155")

    fig.tight_layout(pad=0.25)
    out_p = Path(FIGURES_DIR) / "architecture_flowchart.png"
    fig.savefig(out_p, dpi=300, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"Saved {out_p}")


if __name__ == "__main__":
    main()
