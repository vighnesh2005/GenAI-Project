"""Generate Classic Attention-Is-All-You-Need TikZ-style architecture diagram for ChronoGraphRAG."""

from __future__ import annotations

from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse, FancyBboxPatch, Polygon, Rectangle

from src.config import FIGURES_DIR, ensure_dirs


# Compact print-calibrated dimensions so labels render large and legible at 2-column width
FIG_W, FIG_H = 12.4, 7.0
ASPECT = FIG_W / FIG_H

plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["font.sans-serif"] = ["Arial", "Liberation Sans", "DejaVu Sans"]

# Classic "Attention Is All You Need" (Vaswani et al., 2017) TikZ light palette
BG = "#FFFFFF"
PLATE_FC = "#F2F2F2"     # Neutral gray grouping container
PLATE_EC = "#7A7A7A"

CREAM = "#FDE6C4"        # Warm Cream: compute / parsing / routing / localization / SLM
SKY = "#D8E4F0"          # Pale Sky: history / vectors / cache / SQLite cylinders
STONE = "#E8E8E8"        # Neutral Stone: dedup / 4D graph / working tree / packer / MCP

INK = "#111111"
SUB_INK = "#222222"
ACCENT_BLUE = "#1D4E89"
ACCENT_RUST = "#9A3412"
ACCENT_SLATE = "#374151"


def true_circle(ax, cx: float, cy: float, r_x: float, **kwargs) -> None:
    """Draw an aspect-corrected true geometric circle."""
    ax.add_patch(Ellipse((cx, cy), width=2 * r_x, height=2 * r_x * ASPECT, **kwargs))


def ortho_arrow(
    ax,
    pts: list[tuple[float, float]],
    color: str = INK,
    lw: float = 1.9,
    dashed: bool = False,
    head_len: float = 0.011,
    head_w: float = 0.0068,
    dot_start: bool = False,
) -> None:
    """Draw strictly straight 90-degree orthogonal line ending in a crisp black arrowhead."""
    ls = (0, (5, 3)) if dashed else "-"
    if dot_start:
        true_circle(ax, pts[0][0], pts[0][1], 0.0038, facecolor=color, edgecolor="#FFFFFF", lw=0.8, zorder=10)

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

    px = -uy * head_w
    py = ux * head_w * ASPECT
    tri = Polygon(
        [(x_end, y_end), (x_base + px, y_base + py), (x_base - px, y_base - py)],
        closed=True,
        facecolor=color,
        edgecolor=color,
        lw=0.6,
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
    hatch: str = "..",
    lw: float = 1.6,
    r: float = 0.008,
) -> None:
    """Draw a classic TikZ block with sharp black outline and subtle paper grain."""
    ax.add_patch(
        FancyBboxPatch(
            (x + 0.0025, y - 0.0035), w, h,
            boxstyle=f"round,pad=0.0,rounding_size={r}",
            facecolor="#000000", edgecolor="none", alpha=0.08, zorder=2,
        )
    )
    ax.add_patch(
        FancyBboxPatch(
            (x, y), w, h,
            boxstyle=f"round,pad=0.0,rounding_size={r}",
            facecolor=fc, edgecolor=INK, linewidth=lw, zorder=3,
        )
    )
    if hatch:
        ax.add_patch(
            FancyBboxPatch(
                (x + 0.002, y + 0.002), w - 0.004, h - 0.004,
                boxstyle=f"round,pad=0.0,rounding_size={r}",
                facecolor="none", edgecolor="#9CA3AF", hatch=hatch, linewidth=0.0, alpha=0.22, zorder=4,
            )
        )


def draw_cylinder(ax, cx: float, cy: float, w: float, h: float, fc: str = SKY, label: str = "") -> None:
    """Draw a sharp black-outlined 3D SQLite database cylinder."""
    ry = h * 0.22
    ax.add_patch(Rectangle((cx - w / 2, cy - h / 2 + ry / 2), w, h - ry, facecolor=fc, edgecolor=INK, lw=1.5, zorder=6))
    ax.add_patch(Ellipse((cx, cy - h / 2 + ry / 2), w, ry, facecolor=fc, edgecolor=INK, lw=1.5, zorder=5))
    ax.plot([cx - w / 2 + 0.002, cx + w / 2 - 0.002], [cy - h / 2 + ry / 2, cy - h / 2 + ry / 2], color=fc, lw=2.0, zorder=6)
    ax.add_patch(Ellipse((cx, cy + h / 2 - ry / 2), w, ry, facecolor="#FFFFFF", edgecolor=INK, lw=1.5, zorder=7))
    ax.add_patch(Ellipse((cx, cy + h / 2 - ry / 2), w * 0.90, ry * 0.78, facecolor=fc, edgecolor="none", alpha=0.65, zorder=7))
    if label:
        ax.text(cx, cy - ry * 0.22, label, ha="center", va="center", fontsize=10.2, fontweight="bold", color=INK, zorder=8)


def draw_git_dag_glyph(ax, x0: float, y0: float, w: float, h: float) -> None:
    """Ink git commit DAG nodes + branch glyph."""
    cy = y0 + h * 0.56
    xs = [x0 + w * t for t in (0.12, 0.36, 0.62, 0.86)]
    ax.plot([xs[0], xs[-1]], [cy, cy], color=INK, lw=1.6, zorder=6)
    ax.plot([xs[1], xs[1] + 0.007, xs[2] - 0.007, xs[2]], [cy, cy - h * 0.28, cy - h * 0.28, cy], color=ACCENT_RUST, lw=1.4, zorder=6)
    for idx, cx in enumerate(xs):
        col = ACCENT_RUST if idx == len(xs) - 1 else "#FFFFFF"
        true_circle(ax, cx, cy, 0.0046, facecolor=col, edgecolor=INK, lw=1.1, zorder=7)
    true_circle(ax, (xs[1] + xs[2]) / 2, cy - h * 0.28, 0.0038, facecolor=CREAM, edgecolor=INK, lw=1.0, zorder=7)


def draw_ast_tree_glyph(ax, cx: float, cy: float, w: float, h: float) -> None:
    """Ink AST tree glyph."""
    top = (cx, cy + h * 0.34)
    l1 = (cx - w * 0.32, cy)
    r1 = (cx + w * 0.32, cy)
    l2 = (cx - w * 0.44, cy - h * 0.34)
    l3 = (cx - w * 0.16, cy - h * 0.34)
    for a, b in [(top, l1), (top, r1), (l1, l2), (l1, l3)]:
        ax.plot([a[0], b[0]], [a[1], b[1]], color=INK, lw=1.3, zorder=6)
    for pt, col in [(top, INK), (l1, ACCENT_BLUE), (r1, ACCENT_BLUE), (l2, ACCENT_RUST), (l3, ACCENT_RUST)]:
        ax.add_patch(Rectangle((pt[0] - 0.0045, pt[1] - 0.0045 * ASPECT), 0.009, 0.009 * ASPECT, facecolor=col, edgecolor=INK, lw=0.8, zorder=7))


def draw_vector_and_bm25_glyphs(ax, x_v: float, x_b: float, cy: float) -> None:
    """Dense vector strip and sparse BM25 histogram inside Hybrid Store."""
    shades = [INK, "#4B5563", "#9CA3AF", ACCENT_BLUE, "#64748B"]
    bw = 0.0072
    for i, c in enumerate(shades):
        ax.add_patch(Rectangle((x_v + i * bw, cy - 0.011), bw - 0.001, 0.022, facecolor=c, edgecolor=INK, lw=0.6, zorder=7))
    heights = [0.009, 0.022, 0.013, 0.026, 0.010]
    for i, hh in enumerate(heights):
        ax.add_patch(Rectangle((x_b + i * bw, cy - 0.012), bw - 0.0015, hh, facecolor=INK, edgecolor="none", zorder=7))


def draw_4axis_graph_glyph(ax, cx: float, cy: float, w: float, h: float) -> None:
    """Crisp 4-node graph inside 4-Axis Graph block."""
    pts = [
        (cx - w * 0.28, cy + h * 0.25),
        (cx + w * 0.28, cy + h * 0.25),
        (cx - w * 0.28, cy - h * 0.25),
        (cx + w * 0.28, cy - h * 0.25),
    ]
    edges = [
        (0, 1, INK, "-"),
        (0, 2, ACCENT_BLUE, "-"),
        (1, 3, ACCENT_RUST, "-"),
        (2, 3, ACCENT_SLATE, "--"),
        (0, 3, INK, ":"),
    ]
    for i, j, col, ls in edges:
        ax.plot([pts[i][0], pts[j][0]], [pts[i][1], pts[j][1]], color=col, lw=1.5, linestyle=ls, zorder=6)
    for idx, (px, py) in enumerate(pts):
        col = ACCENT_RUST if idx == 3 else "#FFFFFF"
        true_circle(ax, px, py, 0.0048, facecolor=col, edgecolor=INK, lw=1.1, zorder=7)


def draw_diff_sheet_glyph(ax, cx: float, cy: float, w: float, h: float) -> None:
    """Clean diff file sheet glyph with red/green git lines."""
    x, y = cx - w / 2, cy - h / 2
    ax.add_patch(Rectangle((x, y), w, h, facecolor="#FFFFFF", edgecolor=INK, lw=1.1, zorder=6))
    cols = ["#94A3B8", "#B91C1C", "#15803D", "#15803D", "#94A3B8"]
    for i, col in enumerate(cols):
        ly = y + h * (0.80 - i * 0.16)
        ax.plot([x + w * 0.14, x + w * 0.86], [ly, ly], color=col, lw=1.8, zorder=7)


def draw_bar_decay_glyph(ax, cx: float, cy: float, w: float, h: float) -> None:
    """Crisp ink decaying diversity bar profile."""
    bars = [(1.0, INK), (0.95, INK), (0.68, ACCENT_RUST), (0.49, "#6B7280"), (0.35, "#9CA3AF")]
    bw = w / len(bars)
    for i, (scale, col) in enumerate(bars):
        bx = cx - w / 2 + i * bw + 0.001
        bh = h * scale
        ax.add_patch(Rectangle((bx, cy - h / 2), bw - 0.0025, bh, facecolor=col, edgecolor=INK, lw=0.5, zorder=7))


def draw_chip_glyph(ax, cx: float, cy: float, r_x: float) -> None:
    """Clean black-ink processor chip icon for Local 4B SLM."""
    w, h = 2 * r_x, 2 * r_x * ASPECT
    ax.add_patch(Rectangle((cx - w / 2, cy - h / 2), w, h, facecolor="#FFFFFF", edgecolor=INK, lw=1.5, zorder=7))
    ax.add_patch(Rectangle((cx - w * 0.25, cy - h * 0.25), w * 0.5, h * 0.5, facecolor=INK, edgecolor="none", zorder=8))
    for k in (-0.3, 0.0, 0.3):
        ox, oy = w * k, h * k
        ax.plot([cx + ox, cx + ox], [cy + h / 2, cy + h * 0.72], color=INK, lw=1.2, zorder=6)
        ax.plot([cx + ox, cx + ox], [cy - h / 2, cy - h * 0.72], color=INK, lw=1.2, zorder=6)
        ax.plot([cx + w / 2, cx + w * 0.72], [cy + oy, cy + oy], color=INK, lw=1.2, zorder=6)
        ax.plot([cx - w / 2, cx - w * 0.72], [cy + oy, cy + oy], color=INK, lw=1.2, zorder=6)


def draw_op_circle(ax, cx: float, cy: float, symbol: str) -> None:
    """Classic Attention-Is-All-You-Need circular operator node."""
    true_circle(ax, cx, cy, 0.0155, facecolor="#FFFFFF", edgecolor=INK, lw=1.7, zorder=9)
    ax.text(cx, cy, symbol, ha="center", va="center", fontsize=14.5, fontweight="bold", color=INK, zorder=10)


def main() -> None:
    ensure_dirs()
    fig, ax = plt.subplots(figsize=(FIG_W, FIG_H))
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # =========================================================================
    # NEUTRAL GRAY VASWANI-STYLE ENCLOSURES
    # =========================================================================
    plates = [
        (0.010, 0.055, 0.292, 0.875, "Incremental Git & 4-Axis Graph Indexer"),
        (0.326, 0.055, 0.268, 0.875, "Hot-Chunk Cache & Dual-State"),
        (0.618, 0.055, 0.200, 0.875, "2-Stage Loc & Budget Stack"),
        (0.840, 0.055, 0.148, 0.875, "Agent MCP & SLM"),
    ]
    for idx, (x, y, w, h, lbl) in enumerate(plates):
        ax.add_patch(
            FancyBboxPatch(
                (x, y), w, h,
                boxstyle="round,pad=0.0,rounding_size=0.016",
                facecolor=PLATE_FC, edgecolor=PLATE_EC, linewidth=1.4, zorder=1,
            )
        )
        lx = x + 0.008 if idx == 3 else x + w / 2
        ha = "left" if idx == 3 else "center"
        fs = 10.8 if idx == 3 else 12.0
        ax.text(lx, y + h - 0.015, lbl, ha=ha, va="top", fontsize=fs, fontweight="bold", color=INK, zorder=2)

    # =========================================================================
    # COLUMN 1: INCREMENTAL GIT -> AST -> DEDUP -> HYBRID STORE & 4D GRAPH
    # =========================================================================
    draw_module(ax, 0.022, 0.080, 0.268, 0.100, SKY, hatch="..")
    draw_git_dag_glyph(ax, 0.029, 0.095, 0.062, 0.070)
    ax.text(0.194, 0.148, "Git History Reader", ha="center", va="center", fontsize=12.6, fontweight="bold", color=INK, zorder=8)
    ax.text(0.194, 0.106, "cat-file --batch (c0 -> HEAD)", ha="center", va="center", fontsize=10.2, color=SUB_INK, zorder=8)

    draw_module(ax, 0.022, 0.220, 0.268, 0.105, CREAM, hatch="//")
    draw_ast_tree_glyph(ax, 0.056, 0.272, 0.048, 0.062)
    ax.text(0.192, 0.292, "tree-sitter AST Parser", ha="center", va="center", fontsize=12.6, fontweight="bold", color=INK, zorder=8)
    ax.text(0.192, 0.248, "Mod / Class / Method Spans", ha="center", va="center", fontsize=10.2, color=SUB_INK, zorder=8)

    draw_module(ax, 0.022, 0.365, 0.268, 0.090, STONE, hatch="..")
    ax.text(0.156, 0.426, "SHA-256 Deduplicator", ha="center", va="center", fontsize=12.6, fontweight="bold", color=INK, zorder=8)
    ax.text(0.156, 0.386, "14,824 -> 8,933 (-39.7%)", ha="center", va="center", fontsize=10.6, fontweight="bold", color=ACCENT_RUST, zorder=8)

    draw_module(ax, 0.022, 0.510, 0.130, 0.170, SKY, hatch="..")
    ax.text(0.087, 0.652, "Hybrid Store", ha="center", va="center", fontsize=12.0, fontweight="bold", color=INK, zorder=8)
    draw_vector_and_bm25_glyphs(ax, 0.033, 0.096, 0.602)
    ax.text(0.087, 0.556, "FAISS + BM25\n(jina-code)", ha="center", va="center", fontsize=10.2, color=SUB_INK, linespacing=1.22, zorder=8)

    draw_cylinder(ax, 0.087, 0.790, 0.122, 0.105, SKY, label="SQLite Lineage\nEVOLVES_TO")

    draw_module(ax, 0.160, 0.510, 0.130, 0.330, STONE, hatch="xx")
    ax.text(0.225, 0.812, "4-Axis Graph", ha="center", va="center", fontsize=12.0, fontweight="bold", color=INK, zorder=8)
    draw_4axis_graph_glyph(ax, 0.225, 0.720, 0.084, 0.080)
    ax.text(
        0.225, 0.595,
        "D1-D2 HIER\n+ PageRank\nD3 CALLS/IMP\nD4 EVOLVES+\nCO_CHANGED",
        ha="center", va="center", fontsize=10.2, linespacing=1.24, color=SUB_INK, zorder=8,
    )

    ortho_arrow(ax, [(0.156, 0.180), (0.156, 0.220)])
    ortho_arrow(ax, [(0.156, 0.325), (0.156, 0.365)])
    ortho_arrow(ax, [(0.087, 0.455), (0.087, 0.510)], dot_start=True)
    ortho_arrow(ax, [(0.225, 0.455), (0.225, 0.510)], dot_start=True)
    ortho_arrow(ax, [(0.087, 0.680), (0.087, 0.732)])

    # =========================================================================
    # COLUMN 2: WORKING TREE -> ISOLATION -> DUAL ROUTER & HOT CACHE
    # =========================================================================
    draw_module(ax, 0.338, 0.080, 0.244, 0.110, STONE, hatch="..")
    draw_diff_sheet_glyph(ax, 0.368, 0.135, 0.036, 0.066)
    ax.text(0.484, 0.156, "Live Working Tree", ha="center", va="center", fontsize=12.6, fontweight="bold", color=INK, zorder=8)
    ax.text(0.484, 0.112, "git status diffs", ha="center", va="center", fontsize=10.4, color=SUB_INK, zorder=8)

    draw_cylinder(ax, 0.460, 0.295, 0.214, 0.100, SKY, label="working_overlay (SQLite)\nZero History Pollution")
    ax.plot([0.314, 0.314], [0.075, 0.460], color="#B91C1C", lw=2.1, linestyle=(0, (6, 3)), zorder=9)
    ax.text(0.314, 0.265, "MUTABILITY ISOLATION", rotation=90, ha="center", va="center", fontsize=9.2, fontweight="bold", color="#991B1B",
            bbox=dict(boxstyle="round,pad=0.16", facecolor="#FFFFFF", edgecolor="#B91C1C", lw=1.0), zorder=10)

    draw_module(ax, 0.338, 0.440, 0.244, 0.155, CREAM, hatch="//")
    ax.text(0.460, 0.566, "Dual-State Router", ha="center", va="center", fontsize=12.8, fontweight="bold", color=INK, zorder=8)
    ax.text(
        0.460, 0.494,
        "CURRENT | HIST | DIFF\nWORKING_TREE | PRIOR",
        ha="center", va="center", fontsize=10.4, linespacing=1.28, color=SUB_INK, zorder=8,
    )

    draw_module(ax, 0.338, 0.660, 0.244, 0.210, SKY, hatch="..")
    ax.text(0.460, 0.842, "Two-Tier Hot-Chunk Cache", ha="center", va="center", fontsize=12.5, fontweight="bold", color=INK, zorder=8)
    for r_i in range(3):
        for c_i in range(4):
            hit = (r_i + c_i) % 2 == 0
            ax.add_patch(Rectangle((0.354 + c_i * 0.017, 0.720 + r_i * 0.022), 0.014, 0.018,
                                   facecolor=ACCENT_BLUE if hit else "#FFFFFF", edgecolor=INK, lw=0.8, zorder=7))
    ax.text(0.388, 0.688, "Tier-1 LRU", ha="center", va="center", fontsize=10.0, fontweight="bold", color=INK, zorder=8)
    draw_cylinder(ax, 0.514, 0.750, 0.104, 0.088, STONE, label="Tier-2 DB\n47.8x | 88%")

    ortho_arrow(ax, [(0.460, 0.190), (0.460, 0.242)])
    ortho_arrow(ax, [(0.460, 0.348), (0.460, 0.440)])
    ortho_arrow(ax, [(0.460, 0.660), (0.460, 0.595)])
    ax.text(0.432, 0.628, "Miss", ha="right", va="center", fontsize=10.4, fontweight="bold", color=INK, zorder=9)

    ortho_arrow(ax, [(0.125, 0.510), (0.125, 0.482), (0.338, 0.482)], dot_start=True)

    # =========================================================================
    # COLUMN 3: TRANSFORMER-STYLE VERTICAL COMPUTATION STACK
    # =========================================================================
    draw_op_circle(ax, 0.718, 0.130, r"$\oplus$")
    ax.text(0.738, 0.128, "RRF\nFusion", ha="left", va="center", fontsize=10.2, fontweight="bold", linespacing=1.1, color=INK, zorder=8)

    ortho_arrow(ax, [(0.582, 0.480), (0.606, 0.480), (0.606, 0.130), (0.701, 0.130)], dot_start=True)
    ortho_arrow(ax, [(0.290, 0.560), (0.299, 0.560), (0.299, 0.024), (0.718, 0.024), (0.718, 0.101)], dot_start=True)
    ax.text(0.502, 0.024, "4D Graph Signals (CALLS, EVOLVES, CO_CHANGED, PageRank)", ha="center", va="center", fontsize=10.4, fontweight="bold", color=INK,
            bbox=dict(boxstyle="round,pad=0.20", facecolor=STONE, edgecolor=INK, lw=1.1), zorder=10)

    draw_module(ax, 0.632, 0.220, 0.172, 0.135, CREAM, hatch="..")
    ax.text(0.718, 0.324, "Stage 1: File Scoring", ha="center", va="center", fontsize=12.0, fontweight="bold", color=INK, zorder=8)
    ax.text(0.718, 0.262, "RRF + PageRank +\n1-hop IMPORTS", ha="center", va="center", fontsize=10.2, linespacing=1.22, color=SUB_INK, zorder=8)

    draw_module(ax, 0.632, 0.415, 0.172, 0.175, CREAM, hatch="//")
    ax.text(0.718, 0.562, "Stage 2: 4D Expansion", ha="center", va="center", fontsize=11.8, fontweight="bold", color=INK, zorder=8)
    draw_bar_decay_glyph(ax, 0.718, 0.502, 0.088, 0.044)
    ax.text(0.718, 0.444, "0.72x Diversity Decay\n+ D3-D4 Neighbors", ha="center", va="center", fontsize=10.0, linespacing=1.22, color=SUB_INK, zorder=8)

    draw_module(ax, 0.632, 0.655, 0.172, 0.195, STONE, hatch="..")
    ax.text(0.718, 0.822, "Token Budget Packer", ha="center", va="center", fontsize=11.8, fontweight="bold", color=INK, zorder=8)
    ax.add_patch(Rectangle((0.648, 0.768), 0.140, 0.020, facecolor="#FFFFFF", edgecolor=INK, lw=1.0, zorder=6))
    ax.add_patch(Rectangle((0.648, 0.768), 0.114, 0.020, facecolor=ACCENT_BLUE, edgecolor="none", zorder=7))
    ax.text(0.718, 0.744, "cl100k <= 2,000 tok", ha="center", va="center", fontsize=10.0, fontweight="bold", color=INK, zorder=8)
    ax.text(0.718, 0.692, "Unified Diffs +/-3\nPrune Class > 220", ha="center", va="center", fontsize=10.0, linespacing=1.22, color=SUB_INK, zorder=8)

    ortho_arrow(ax, [(0.718, 0.158), (0.718, 0.220)])
    ortho_arrow(ax, [(0.718, 0.355), (0.718, 0.415)])
    ortho_arrow(ax, [(0.718, 0.590), (0.718, 0.655)])

    # =========================================================================
    # COLUMN 4: 6-TOOL MCP INTERFACE -> LOCAL 4B SLM CHIP
    # =========================================================================
    draw_module(ax, 0.848, 0.515, 0.132, 0.345, STONE, hatch="..")
    ax.text(0.914, 0.835, "6-Tool MCP", ha="center", va="center", fontsize=12.0, fontweight="bold", color=INK, zorder=8)
    tools = ["repo_outline", "search", "graph_neighborhood", "impact_analysis", "symbol_history", "session_stats"]
    for idx, tname in enumerate(tools):
        ty = 0.772 - idx * 0.044
        ax.add_patch(FancyBboxPatch((0.855, ty), 0.118, 0.034, boxstyle="round,pad=0.0,rounding_size=0.005",
                                    facecolor="#FFFFFF", edgecolor=INK, lw=1.0, zorder=7))
        ax.text(0.914, ty + 0.017, tname, ha="center", va="center", fontsize=9.2, fontweight="bold", color=INK, zorder=8)

    draw_module(ax, 0.848, 0.140, 0.132, 0.265, CREAM, hatch="//")
    draw_chip_glyph(ax, 0.914, 0.320, 0.014)
    ax.text(0.914, 0.232, "Local 4B SLM", ha="center", va="center", fontsize=12.0, fontweight="bold", color=INK, zorder=8)
    ax.text(0.914, 0.178, "Gemma 4 E4B\nQwen 3 / Gemma 3", ha="center", va="center", fontsize=10.0, linespacing=1.22, color=SUB_INK, zorder=8)

    ortho_arrow(ax, [(0.804, 0.740), (0.848, 0.740)], dot_start=True)
    ortho_arrow(ax, [(0.914, 0.515), (0.914, 0.405)])

    # Top Express Cache Hit Bypass Rail
    ortho_arrow(
        ax,
        [(0.582, 0.775), (0.606, 0.775), (0.606, 0.964), (0.968, 0.964), (0.968, 0.860)],
        color=INK,
        lw=2.0,
        dashed=True,
        dot_start=True,
    )
    ax.text(0.785, 0.964, "Warm Cache Hit (~40 ms)", ha="center", va="center", fontsize=10.8, fontweight="bold", color=INK,
            bbox=dict(boxstyle="round,pad=0.20", facecolor=SKY, edgecolor=INK, lw=1.1), zorder=10)

    ax.text(0.305, 0.964, "Agent Query q + Budget B", ha="right", va="center", fontsize=10.8, fontweight="bold", color=INK,
            bbox=dict(boxstyle="round,pad=0.20", facecolor=CREAM, edgecolor=INK, lw=1.1), zorder=10)
    ortho_arrow(ax, [(0.309, 0.964), (0.460, 0.964), (0.460, 0.870)])

    fig.tight_layout(pad=0.25)
    out_p = Path(FIGURES_DIR) / "architecture_flowchart.png"
    fig.savefig(out_p, dpi=300, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"Saved {out_p}")


if __name__ == "__main__":
    main()
