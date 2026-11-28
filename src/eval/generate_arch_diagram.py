"""Generate authoritative dark-toned, Transformer-inspired architecture diagram for ChronoGraphRAG."""

from __future__ import annotations

from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse, FancyBboxPatch, Polygon, Rectangle

from src.config import FIGURES_DIR, ensure_dirs


FIG_W, FIG_H = 16.5, 9.2
ASPECT = FIG_W / FIG_H

# Authoritative dark systems-paper palette (no washed-out pastels / no neon)
BG = "#FFFFFF"
INK = "#111827"
PLATE_FC = "#F1F3F6"
PLATE_EC = "#475569"

NAVY = "#1B314B"        # Git / Hybrid Store / Embeddings
NAVY_EDGE = "#0F1D2E"
PINE = "#1D3B32"        # AST / Cache / Working Overlay
PINE_EDGE = "#0F241E"
OXBLOOD = "#5C2224"     # 4-Axis Graph / Dual Router / SLM Chip
OXBLOOD_EDGE = "#381214"
GUNMETAL = "#2B3042"    # Localization Stages
GUNMETAL_EDGE = "#181B26"
PLUM = "#3D263C"        # Token Budget Packer
PLUM_EDGE = "#241423"
CHARCOAL = "#1F242D"    # MCP Interface / Dark accents
GOLD = "#D97706"        # Crisp muted gold technical highlights
STEEL = "#94A3B8"

ARROW_DARK = "#111827"
ARROW_CACHE = "#14532D"
ARROW_GRAPH = "#7F1D1D"
ARROW_WT = "#78350F"


def true_circle(ax, cx: float, cy: float, r_x: float, **kwargs) -> None:
    """Draw an aspect-corrected true geometric circle."""
    ax.add_patch(Ellipse((cx, cy), width=2 * r_x, height=2 * r_x * ASPECT, **kwargs))


def ortho_arrow(
    ax,
    pts: list[tuple[float, float]],
    color: str = ARROW_DARK,
    lw: float = 2.4,
    dashed: bool = False,
    head_len: float = 0.011,
    head_w: float = 0.0072,
    dot_start: bool = False,
) -> None:
    """Draw strictly straight 90-degree orthogonal connector ending in a crisp vector triangle."""
    ls = (0, (5, 3)) if dashed else "-"
    if dot_start:
        true_circle(ax, pts[0][0], pts[0][1], 0.0040, facecolor=color, edgecolor="white", lw=0.9, zorder=10)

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
    ec: str,
    hatch: str = "..",
    hatch_ec: str = "#FFFFFF",
    lw: float = 1.9,
    r: float = 0.008,
) -> None:
    """Draw a dense dark textured architectural block with sharp rim."""
    ax.add_patch(
        FancyBboxPatch(
            (x + 0.0035, y - 0.0045), w, h,
            boxstyle=f"round,pad=0.0,rounding_size={r}",
            facecolor="#000000", edgecolor="none", alpha=0.18, zorder=2,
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
                facecolor="none", edgecolor=hatch_ec, hatch=hatch, linewidth=0.0, alpha=0.12, zorder=4,
            )
        )


def draw_cylinder(ax, cx: float, cy: float, w: float, h: float, fc: str, ec: str, label: str = "") -> None:
    """Draw a rich dark 3D database cylinder glyph with crisp light text."""
    ry = h * 0.22
    ax.add_patch(Rectangle((cx - w / 2, cy - h / 2 + ry / 2), w, h - ry, facecolor=fc, edgecolor=ec, lw=1.6, zorder=6))
    ax.add_patch(Ellipse((cx, cy - h / 2 + ry / 2), w, ry, facecolor=fc, edgecolor=ec, lw=1.6, zorder=5))
    ax.plot([cx - w / 2 + 0.002, cx + w / 2 - 0.002], [cy - h / 2 + ry / 2, cy - h / 2 + ry / 2], color=fc, lw=2.2, zorder=6)
    ax.add_patch(Ellipse((cx, cy + h / 2 - ry / 2), w, ry, facecolor="#CBD5E1", edgecolor=ec, lw=1.6, zorder=7))
    ax.add_patch(Ellipse((cx, cy + h / 2 - ry / 2), w * 0.90, ry * 0.78, facecolor=fc, edgecolor="none", alpha=0.65, zorder=7))
    if label:
        ax.text(cx, cy - ry * 0.22, label, ha="center", va="center", fontsize=11.0, fontweight="bold", color="#FFFFFF", zorder=8)


def draw_git_dag_glyph(ax, x0: float, y0: float, w: float, h: float) -> None:
    """Crisp bright-on-dark commit DAG glyph."""
    cy = y0 + h * 0.56
    xs = [x0 + w * t for t in (0.12, 0.36, 0.62, 0.86)]
    ax.plot([xs[0], xs[-1]], [cy, cy], color="#E2E8F0", lw=1.8, zorder=6)
    ax.plot([xs[1], xs[1] + 0.007, xs[2] - 0.007, xs[2]], [cy, cy - h * 0.28, cy - h * 0.28, cy], color="#F59E0B", lw=1.5, zorder=6)
    for idx, cx in enumerate(xs):
        col = "#F59E0B" if idx == len(xs) - 1 else "#FFFFFF"
        true_circle(ax, cx, cy, 0.0046, facecolor=col, edgecolor=NAVY_EDGE, lw=0.9, zorder=7)
    true_circle(ax, (xs[1] + xs[2]) / 2, cy - h * 0.28, 0.0038, facecolor="#FBBF24", edgecolor=NAVY_EDGE, lw=0.8, zorder=7)


def draw_ast_tree_glyph(ax, cx: float, cy: float, w: float, h: float) -> None:
    """Crisp light-on-dark AST tree glyph."""
    top = (cx, cy + h * 0.34)
    l1 = (cx - w * 0.32, cy)
    r1 = (cx + w * 0.32, cy)
    l2 = (cx - w * 0.44, cy - h * 0.34)
    l3 = (cx - w * 0.16, cy - h * 0.34)
    for a, b in [(top, l1), (top, r1), (l1, l2), (l1, l3)]:
        ax.plot([a[0], b[0]], [a[1], b[1]], color="#E2E8F0", lw=1.5, zorder=6)
    for pt, col in [(top, "#FFFFFF"), (l1, "#FBBF24"), (r1, "#FBBF24"), (l2, "#93C5FD"), (l3, "#93C5FD")]:
        ax.add_patch(Rectangle((pt[0] - 0.0045, pt[1] - 0.0045 * ASPECT), 0.009, 0.009 * ASPECT, facecolor=col, edgecolor=PINE_EDGE, lw=0.7, zorder=7))


def draw_vector_and_bm25_glyphs(ax, x_v: float, x_b: float, cy: float) -> None:
    """High-contrast vector tiles and sparse histogram inside dark Hybrid Vectors block."""
    shades = ["#E2E8F0", "#93C5FD", "#3B82F6", "#F8FAFC", "#60A5FA"]
    bw = 0.0072
    for i, c in enumerate(shades):
        ax.add_patch(Rectangle((x_v + i * bw, cy - 0.011), bw - 0.001, 0.022, facecolor=c, edgecolor=NAVY_EDGE, lw=0.5, zorder=7))
    heights = [0.009, 0.022, 0.013, 0.026, 0.010]
    for i, hh in enumerate(heights):
        ax.add_patch(Rectangle((x_b + i * bw, cy - 0.012), bw - 0.0015, hh, facecolor="#F59E0B", edgecolor="none", zorder=7))


def draw_4axis_graph_glyph(ax, cx: float, cy: float, w: float, h: float) -> None:
    """Crisp 4-node graph inside dark 4-Axis Graph block."""
    pts = [
        (cx - w * 0.28, cy + h * 0.25),
        (cx + w * 0.28, cy + h * 0.25),
        (cx - w * 0.28, cy - h * 0.25),
        (cx + w * 0.28, cy - h * 0.25),
    ]
    edges = [
        (0, 1, "#FFFFFF", "-"),
        (0, 2, "#93C5FD", "-"),
        (1, 3, "#FBBF24", "-"),
        (2, 3, "#E2E8F0", "--"),
        (0, 3, "#F59E0B", ":"),
    ]
    for i, j, col, ls in edges:
        ax.plot([pts[i][0], pts[j][0]], [pts[i][1], pts[j][1]], color=col, lw=1.6, linestyle=ls, zorder=6)
    for idx, (px, py) in enumerate(pts):
        col = "#F59E0B" if idx == 3 else "#FFFFFF"
        true_circle(ax, px, py, 0.0048, facecolor=col, edgecolor=OXBLOOD_EDGE, lw=0.8, zorder=7)


def draw_diff_sheet_glyph(ax, cx: float, cy: float, w: float, h: float) -> None:
    """Diff sheet glyph inside dark Working Tree block."""
    x, y = cx - w / 2, cy - h / 2
    ax.add_patch(Rectangle((x, y), w, h, facecolor="#F8FAFC", edgecolor=GOLD, lw=1.2, zorder=6))
    cols = ["#94A3B8", "#B91C1C", "#15803D", "#15803D", "#94A3B8"]
    for i, col in enumerate(cols):
        ly = y + h * (0.80 - i * 0.16)
        ax.plot([x + w * 0.14, x + w * 0.86], [ly, ly], color=col, lw=2.0, zorder=7)


def draw_bar_decay_glyph(ax, cx: float, cy: float, w: float, h: float) -> None:
    """Crisp gold/white decaying diversity bar profile."""
    bars = [(1.0, "#FFFFFF"), (0.95, "#FFFFFF"), (0.68, "#F59E0B"), (0.49, "#94A3B8"), (0.35, "#64748B")]
    bw = w / len(bars)
    for i, (scale, col) in enumerate(bars):
        bx = cx - w / 2 + i * bw + 0.001
        bh = h * scale
        ax.add_patch(Rectangle((bx, cy - h / 2), bw - 0.0025, bh, facecolor=col, edgecolor="none", zorder=7))


def draw_chip_glyph(ax, cx: float, cy: float, r_x: float) -> None:
    """Metallic processor chip glyph inside dark Local SLM block."""
    w, h = 2 * r_x, 2 * r_x * ASPECT
    ax.add_patch(Rectangle((cx - w / 2, cy - h / 2), w, h, facecolor="#0F172A", edgecolor="#F59E0B", lw=1.6, zorder=7))
    ax.add_patch(Rectangle((cx - w * 0.25, cy - h * 0.25), w * 0.5, h * 0.5, facecolor="#F59E0B", edgecolor="#FFFFFF", lw=0.7, zorder=8))
    for k in (-0.3, 0.0, 0.3):
        ox, oy = w * k, h * k
        ax.plot([cx + ox, cx + ox], [cy + h / 2, cy + h * 0.72], color="#E2E8F0", lw=1.3, zorder=6)
        ax.plot([cx + ox, cx + ox], [cy - h / 2, cy - h * 0.72], color="#E2E8F0", lw=1.3, zorder=6)
        ax.plot([cx + w / 2, cx + w * 0.72], [cy + oy, cy + oy], color="#E2E8F0", lw=1.3, zorder=6)
        ax.plot([cx - w / 2, cx - w * 0.72], [cy + oy, cy + oy], color="#E2E8F0", lw=1.3, zorder=6)


def draw_op_circle(ax, cx: float, cy: float, symbol: str) -> None:
    """High-contrast Transformer-style circular operator node."""
    true_circle(ax, cx, cy, 0.0155, facecolor="#111827", edgecolor=OXBLOOD, lw=2.0, zorder=9)
    ax.text(cx, cy, symbol, ha="center", va="center", fontsize=16.0, fontweight="bold", color="#FFFFFF", zorder=10)


def main() -> None:
    ensure_dirs()
    fig, ax = plt.subplots(figsize=(FIG_W, FIG_H))
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # =========================================================================
    # COHESIVE NEUTRAL-SLATE ENCLOSING PLATES (Attention-Is-All-You-Need style)
    # =========================================================================
    plates = [
        (0.012, 0.055, 0.285, 0.875, "Incremental Git & 4-Axis Graph Indexer"),
        (0.322, 0.055, 0.285, 0.875, "Hot-Chunk Cache & Dual-State Isolation"),
        (0.632, 0.055, 0.195, 0.875, "2-Stage Loc & Budget Stack"),
        (0.848, 0.055, 0.140, 0.875, "Agent MCP & SLM"),
    ]
    for idx, (x, y, w, h, lbl) in enumerate(plates):
        ax.add_patch(
            FancyBboxPatch(
                (x, y), w, h,
                boxstyle="round,pad=0.0,rounding_size=0.016",
                facecolor=PLATE_FC, edgecolor=PLATE_EC, linewidth=1.5, zorder=1,
            )
        )
        lx = x + 0.010 if idx == 3 else x + w / 2
        ha = "left" if idx == 3 else "center"
        ax.text(lx, y + h - 0.016, lbl, ha=ha, va="top", fontsize=12.4, fontweight="bold", color=INK, zorder=2)

    # =========================================================================
    # COLUMN 1: DARK AUTHORITATIVE SYSTEM BLOCKS + LARGE CRISP TYPOGRAPHY
    # =========================================================================
    draw_module(ax, 0.024, 0.080, 0.260, 0.100, NAVY, NAVY_EDGE, hatch="..")
    draw_git_dag_glyph(ax, 0.032, 0.095, 0.068, 0.070)
    ax.text(0.194, 0.148, "Git History Reader", ha="center", va="center", fontsize=13.5, fontweight="bold", color="#FFFFFF", zorder=8)
    ax.text(0.194, 0.108, "cat-file --batch (c0 -> HEAD)", ha="center", va="center", fontsize=11.0, color="#E2E8F0", zorder=8)

    draw_module(ax, 0.024, 0.220, 0.260, 0.105, PINE, PINE_EDGE, hatch="//")
    draw_ast_tree_glyph(ax, 0.060, 0.272, 0.052, 0.064)
    ax.text(0.190, 0.292, "tree-sitter AST Parser", ha="center", va="center", fontsize=13.5, fontweight="bold", color="#FFFFFF", zorder=8)
    ax.text(0.190, 0.248, "Mod / Class / Method Spans", ha="center", va="center", fontsize=11.0, color="#E2E8F0", zorder=8)

    draw_module(ax, 0.024, 0.365, 0.260, 0.090, OXBLOOD, OXBLOOD_EDGE, hatch="..")
    ax.text(0.154, 0.426, "SHA-256 Deduplicator", ha="center", va="center", fontsize=13.5, fontweight="bold", color="#FFFFFF", zorder=8)
    ax.text(0.154, 0.386, "14,824 -> 8,933 (-39.7%)", ha="center", va="center", fontsize=11.2, color="#FDE68A", fontweight="bold", zorder=8)

    draw_module(ax, 0.024, 0.510, 0.128, 0.170, NAVY, NAVY_EDGE, hatch="..")
    ax.text(0.088, 0.652, "Hybrid Store", ha="center", va="center", fontsize=12.8, fontweight="bold", color="#FFFFFF", zorder=8)
    draw_vector_and_bm25_glyphs(ax, 0.036, 0.098, 0.602)
    ax.text(0.088, 0.556, "FAISS + BM25\n(jina-code)", ha="center", va="center", fontsize=10.8, color="#E2E8F0", linespacing=1.25, zorder=8)

    draw_cylinder(ax, 0.088, 0.790, 0.118, 0.105, CHARCOAL, NAVY_EDGE, label="SQLite Lineage\nEVOLVES_TO")

    draw_module(ax, 0.162, 0.510, 0.122, 0.330, OXBLOOD, OXBLOOD_EDGE, hatch="xx")
    ax.text(0.223, 0.812, "4-Axis Graph", ha="center", va="center", fontsize=12.8, fontweight="bold", color="#FFFFFF", zorder=8)
    draw_4axis_graph_glyph(ax, 0.223, 0.720, 0.084, 0.080)
    ax.text(
        0.223, 0.595,
        "D1-D2 HIER\n+ PageRank\nD3 CALLS/IMP\nD4 EVOLVES+\nCO_CHANGED",
        ha="center", va="center", fontsize=10.8, linespacing=1.28, color="#F8FAFC", zorder=8,
    )

    ortho_arrow(ax, [(0.154, 0.180), (0.154, 0.220)])
    ortho_arrow(ax, [(0.154, 0.325), (0.154, 0.365)])
    ortho_arrow(ax, [(0.088, 0.455), (0.088, 0.510)], dot_start=True)
    ortho_arrow(ax, [(0.223, 0.455), (0.223, 0.510)], color=ARROW_GRAPH, dot_start=True)
    ortho_arrow(ax, [(0.088, 0.680), (0.088, 0.732)])

    # =========================================================================
    # COLUMN 2: WORKING TREE -> ISOLATION -> DUAL ROUTER & HOT CACHE
    # =========================================================================
    draw_module(ax, 0.336, 0.080, 0.256, 0.110, CHARCOAL, "#0F172A", hatch="..")
    draw_diff_sheet_glyph(ax, 0.368, 0.135, 0.038, 0.066)
    ax.text(0.490, 0.156, "Live Working Tree", ha="center", va="center", fontsize=13.5, fontweight="bold", color="#FFFFFF", zorder=8)
    ax.text(0.490, 0.112, "git status diffs", ha="center", va="center", fontsize=11.2, color="#E2E8F0", zorder=8)

    draw_cylinder(ax, 0.464, 0.295, 0.220, 0.100, PINE, PINE_EDGE, label="working_overlay (SQLite)\nZero History Pollution")
    ax.plot([0.310, 0.310], [0.075, 0.460], color="#991B1B", lw=2.4, linestyle=(0, (6, 3)), zorder=9)
    ax.text(0.310, 0.265, "MUTABILITY ISOLATION", rotation=90, ha="center", va="center", fontsize=9.8, fontweight="bold", color="#FFFFFF",
            bbox=dict(boxstyle="round,pad=0.18", facecolor="#991B1B", edgecolor="#450A0A", lw=1.0), zorder=10)

    draw_module(ax, 0.336, 0.440, 0.256, 0.155, OXBLOOD, OXBLOOD_EDGE, hatch="//")
    ax.text(0.464, 0.566, "Dual-State Router", ha="center", va="center", fontsize=13.8, fontweight="bold", color="#FFFFFF", zorder=8)
    ax.text(
        0.464, 0.494,
        "CURRENT | HIST | DIFF\nWORKING_TREE | PRIOR",
        ha="center", va="center", fontsize=11.2, linespacing=1.32, color="#F8FAFC", zorder=8,
    )

    draw_module(ax, 0.336, 0.660, 0.256, 0.210, PINE, PINE_EDGE, hatch="..")
    ax.text(0.464, 0.842, "Two-Tier Hot-Chunk Cache", ha="center", va="center", fontsize=13.5, fontweight="bold", color="#FFFFFF", zorder=8)
    for r_i in range(3):
        for c_i in range(4):
            hit = (r_i + c_i) % 2 == 0
            ax.add_patch(Rectangle((0.354 + c_i * 0.017, 0.720 + r_i * 0.022), 0.014, 0.018,
                                   facecolor="#F59E0B" if hit else "#64748B", edgecolor=PINE_EDGE, lw=0.7, zorder=7))
    ax.text(0.388, 0.690, "Tier-1 LRU", ha="center", va="center", fontsize=10.5, fontweight="bold", color="#F8FAFC", zorder=8)
    draw_cylinder(ax, 0.522, 0.750, 0.104, 0.088, CHARCOAL, PINE_EDGE, label="Tier-2 DB\n47.8x | 88%")

    ortho_arrow(ax, [(0.464, 0.190), (0.464, 0.242)], color=ARROW_WT)
    ortho_arrow(ax, [(0.464, 0.348), (0.464, 0.440)], color=ARROW_WT)
    ortho_arrow(ax, [(0.464, 0.660), (0.464, 0.595)], color=ARROW_CACHE)
    ax.text(0.436, 0.628, "Miss", ha="right", va="center", fontsize=11.0, fontweight="bold", color=INK, zorder=9)

    ortho_arrow(ax, [(0.125, 0.510), (0.125, 0.482), (0.336, 0.482)], color=NAVY_EDGE, dot_start=True)

    # =========================================================================
    # COLUMN 3: TRANSFORMER-STYLE VERTICAL COMPUTATION STACK
    # =========================================================================
    draw_op_circle(ax, 0.730, 0.130, "⊕")
    ax.text(0.730, 0.078, "RRF Fusion", ha="center", va="center", fontsize=11.2, fontweight="bold", color=INK, zorder=8)

    ortho_arrow(ax, [(0.592, 0.480), (0.618, 0.480), (0.618, 0.130), (0.713, 0.130)], color=ARROW_DARK, dot_start=True)
    ortho_arrow(ax, [(0.284, 0.560), (0.294, 0.560), (0.294, 0.024), (0.730, 0.024), (0.730, 0.101)], color=ARROW_GRAPH, dot_start=True)
    ax.text(0.505, 0.024, "4D Graph Signals (CALLS, EVOLVES, CO_CHANGED, PageRank)", ha="center", va="center", fontsize=10.8, fontweight="bold", color="#FFFFFF",
            bbox=dict(boxstyle="round,pad=0.22", facecolor=OXBLOOD, edgecolor=OXBLOOD_EDGE, lw=1.1), zorder=10)

    draw_module(ax, 0.646, 0.220, 0.168, 0.135, GUNMETAL, GUNMETAL_EDGE, hatch="..")
    ax.text(0.730, 0.324, "Stage 1: File Scoring", ha="center", va="center", fontsize=12.8, fontweight="bold", color="#FFFFFF", zorder=8)
    ax.text(0.730, 0.262, "RRF + PageRank +\n1-hop IMPORTS", ha="center", va="center", fontsize=10.8, linespacing=1.25, color="#E2E8F0", zorder=8)

    draw_module(ax, 0.646, 0.415, 0.168, 0.175, GUNMETAL, GUNMETAL_EDGE, hatch="//")
    ax.text(0.730, 0.562, "Stage 2: 4D Expansion", ha="center", va="center", fontsize=12.6, fontweight="bold", color="#FFFFFF", zorder=8)
    draw_bar_decay_glyph(ax, 0.730, 0.502, 0.088, 0.044)
    ax.text(0.730, 0.444, "0.72x Diversity Decay\n+ D3-D4 Neighbors", ha="center", va="center", fontsize=10.6, linespacing=1.24, color="#E2E8F0", zorder=8)

    draw_module(ax, 0.646, 0.655, 0.168, 0.195, PLUM, PLUM_EDGE, hatch="..")
    ax.text(0.730, 0.822, "Token Budget Packer", ha="center", va="center", fontsize=12.6, fontweight="bold", color="#FFFFFF", zorder=8)
    ax.add_patch(Rectangle((0.662, 0.768), 0.136, 0.020, facecolor="#111827", edgecolor="#F8FAFC", lw=1.0, zorder=6))
    ax.add_patch(Rectangle((0.662, 0.768), 0.110, 0.020, facecolor="#F59E0B", edgecolor="none", zorder=7))
    ax.text(0.730, 0.744, "cl100k <= 2,000 tok", ha="center", va="center", fontsize=10.5, fontweight="bold", color="#FDE68A", zorder=8)
    ax.text(0.730, 0.692, "Unified Diffs +/-3\nPrune Class > 220", ha="center", va="center", fontsize=10.6, linespacing=1.25, color="#F8FAFC", zorder=8)

    ortho_arrow(ax, [(0.730, 0.158), (0.730, 0.220)])
    ortho_arrow(ax, [(0.730, 0.355), (0.730, 0.415)])
    ortho_arrow(ax, [(0.730, 0.590), (0.730, 0.655)])

    # =========================================================================
    # COLUMN 4: 6-TOOL MCP INTERFACE -> LOCAL 4B SLM CHIP
    # =========================================================================
    draw_module(ax, 0.856, 0.515, 0.124, 0.345, CHARCOAL, "#0F172A", hatch="..")
    ax.text(0.918, 0.835, "6-Tool MCP", ha="center", va="center", fontsize=12.8, fontweight="bold", color="#FFFFFF", zorder=8)
    tools = ["repo_outline", "search", "graph_neighborhood", "impact_analysis", "symbol_history", "session_stats"]
    for idx, tname in enumerate(tools):
        ty = 0.772 - idx * 0.044
        ax.add_patch(FancyBboxPatch((0.863, ty), 0.110, 0.034, boxstyle="round,pad=0.0,rounding_size=0.005",
                                    facecolor="#334155", edgecolor="#94A3B8", lw=0.9, zorder=7))
        ax.text(0.918, ty + 0.017, tname, ha="center", va="center", fontsize=9.6, fontweight="bold", color="#FFFFFF", zorder=8)

    draw_module(ax, 0.856, 0.140, 0.124, 0.265, OXBLOOD, OXBLOOD_EDGE, hatch="//")
    draw_chip_glyph(ax, 0.918, 0.320, 0.014)
    ax.text(0.918, 0.232, "Local 4B SLM", ha="center", va="center", fontsize=12.8, fontweight="bold", color="#FFFFFF", zorder=8)
    ax.text(0.918, 0.178, "Gemma 4 E4B\nQwen 3 / Gemma 3", ha="center", va="center", fontsize=10.5, linespacing=1.25, color="#FDE68A", zorder=8)

    ortho_arrow(ax, [(0.814, 0.740), (0.856, 0.740)], color=ARROW_DARK, dot_start=True)
    ortho_arrow(ax, [(0.918, 0.515), (0.918, 0.405)], color=ARROW_DARK)

    # Top Express Cache Hit Bypass Rail
    ortho_arrow(
        ax,
        [(0.592, 0.775), (0.616, 0.775), (0.616, 0.964), (0.968, 0.964), (0.968, 0.860)],
        color=ARROW_CACHE,
        lw=2.5,
        dashed=True,
        dot_start=True,
    )
    ax.text(0.790, 0.964, "Warm Cache Hit (~40 ms)", ha="center", va="center", fontsize=11.4, fontweight="bold", color="#FFFFFF",
            bbox=dict(boxstyle="round,pad=0.22", facecolor=PINE, edgecolor=PINE_EDGE, lw=1.1), zorder=10)

    ax.text(0.305, 0.964, "Agent Query q + Budget B", ha="right", va="center", fontsize=11.4, fontweight="bold", color="#FFFFFF",
            bbox=dict(boxstyle="round,pad=0.22", facecolor=NAVY, edgecolor=NAVY_EDGE, lw=1.1), zorder=10)
    ortho_arrow(ax, [(0.309, 0.964), (0.464, 0.964), (0.464, 0.870)], color=ARROW_DARK)

    fig.tight_layout(pad=0.25)
    out_p = Path(FIGURES_DIR) / "architecture_flowchart.png"
    fig.savefig(out_p, dpi=300, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"Saved {out_p}")


if __name__ == "__main__":
    main()
