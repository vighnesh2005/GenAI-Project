"""Generate publication-grade textured architecture diagram for ChronoGraphRAG."""

from __future__ import annotations

from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch
from matplotlib.path import Path as MplPath
import matplotlib.patches as mpatches

from src.config import FIGURES_DIR, ensure_dirs


def draw_stage_lane(
    ax,
    x: float,
    y: float,
    w: float,
    h: float,
    label: str,
    fc: str,
    ec: str,
    label_color: str,
) -> None:
    """Draw a subtle textured stage container enclosing related pipeline cards."""
    lane = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.0,rounding_size=0.014",
        facecolor=fc,
        edgecolor=ec,
        linewidth=1.1,
        linestyle=(0, (4, 3)),
        zorder=1,
    )
    ax.add_patch(lane)
    ax.text(
        x + w / 2,
        y + h - 0.020,
        label,
        ha="center",
        va="top",
        fontsize=11.3,
        fontweight="bold",
        color=label_color,
        fontfamily="DejaVu Sans",
        zorder=2,
    )


def draw_textured_card(
    ax,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    body: str,
    header_fc: str,
    body_fc: str,
    ec: str,
    hatch: str = "...",
    hatch_color: str = "#DCE2EA",
    dark: bool = False,
) -> None:
    """Draw a sharp, shadowed architectural card with subtle geometric hatch texture and header band."""
    r = 0.012
    # Soft drop shadow
    shadow = FancyBboxPatch(
        (x + 0.004, y - 0.006),
        w,
        h,
        boxstyle=f"round,pad=0.0,rounding_size={r}",
        facecolor="#1E293B",
        edgecolor="none",
        alpha=0.10,
        zorder=3,
    )
    ax.add_patch(shadow)

    # Solid card base
    card = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=f"round,pad=0.0,rounding_size={r}",
        facecolor=body_fc,
        edgecolor=ec,
        linewidth=1.8,
        zorder=4,
    )
    ax.add_patch(card)

    # Clipped subtle surface texture inside card body
    tex = FancyBboxPatch(
        (x + 0.002, y + 0.002),
        w - 0.004,
        h - 0.004,
        boxstyle=f"round,pad=0.0,rounding_size={r}",
        facecolor="none",
        edgecolor=hatch_color,
        hatch=hatch,
        linewidth=0.0,
        alpha=0.45 if not dark else 0.18,
        zorder=5,
    )
    ax.add_patch(tex)

    # Distinct header band clipped cleanly at top of card
    hdr_h = min(0.068, h * 0.34)
    hdr = FancyBboxPatch(
        (x, y + h - hdr_h),
        w,
        hdr_h,
        boxstyle=f"round,pad=0.0,rounding_size={r}",
        facecolor=header_fc,
        edgecolor=ec,
        linewidth=1.4,
        zorder=6,
    )
    ax.add_patch(hdr)
    # Square off bottom corners of header band cleanly
    hdr_rect = mpatches.Rectangle(
        (x + 0.001, y + h - hdr_h),
        w - 0.002,
        hdr_h * 0.45,
        facecolor=header_fc,
        edgecolor="none",
        zorder=6,
    )
    ax.add_patch(hdr_rect)

    # Re-stroke clean outer border over header join
    border = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=f"round,pad=0.0,rounding_size={r}",
        facecolor="none",
        edgecolor=ec,
        linewidth=1.8,
        zorder=7,
    )
    ax.add_patch(border)

    ax.text(
        x + w / 2,
        y + h - hdr_h / 2,
        title,
        ha="center",
        va="center",
        fontsize=13.2,
        fontweight="bold",
        color="#FFFFFF",
        fontfamily="DejaVu Sans",
        zorder=8,
    )
    body_color = "#F1F5F9" if dark else "#111827"
    ax.text(
        x + w / 2,
        y + (h - hdr_h) * 0.50,
        body,
        ha="center",
        va="center",
        fontsize=11.8,
        fontweight="medium",
        linespacing=1.40,
        color=body_color,
        fontfamily="DejaVu Sans",
        bbox=dict(
            boxstyle="round,pad=0.22",
            facecolor=body_fc,
            edgecolor="none",
            alpha=0.78 if not dark else 0.65,
        ),
        zorder=8,
    )


def draw_connector(
    ax,
    pts: list[tuple[float, float]],
    color: str = "#2C3E50",
    lw: float = 2.2,
    rad: float = 0.0,
    dashed: bool = False,
) -> None:
    """Draw crisp vector connector with circular origin port and sharp filled arrowhead."""
    x0, y0 = pts[0]
    ax.add_patch(Circle((x0, y0), radius=0.0042, facecolor=color, edgecolor="white", lw=0.9, zorder=9))

    ls = (0, (5, 3)) if dashed else "-"
    if len(pts) == 2:
        arrow = FancyArrowPatch(
            pts[0],
            pts[1],
            arrowstyle="-|>,head_length=8.5,head_width=5.2",
            connectionstyle=f"arc3,rad={rad}",
            color=color,
            linewidth=lw,
            linestyle=ls,
            shrinkA=0,
            shrinkB=2,
            zorder=9,
        )
        ax.add_patch(arrow)
        return

    # Rounded polyline with final arrow segment
    xs = [p[0] for p in pts[:-1]]
    ys = [p[1] for p in pts[:-1]]
    ax.plot(xs, ys, color=color, linewidth=lw, linestyle=ls, solid_capstyle="round", solid_joinstyle="round", zorder=8)
    arrow = FancyArrowPatch(
        pts[-2],
        pts[-1],
        arrowstyle="-|>,head_length=8.5,head_width=5.2",
        color=color,
        linewidth=lw,
        linestyle=ls,
        shrinkA=0,
        shrinkB=2,
        zorder=9,
    )
    ax.add_patch(arrow)


def draw_label_pill(ax, x: float, y: float, text: str, color: str = "#2C3E50") -> None:
    """Place a small, legible pill tag on connector routes."""
    ax.text(
        x,
        y,
        text,
        ha="center",
        va="center",
        fontsize=9.2,
        fontweight="bold",
        color=color,
        bbox=dict(boxstyle="round,pad=0.22", facecolor="#FAF9F6", edgecolor=color, linewidth=0.9, alpha=0.96),
        zorder=10,
    )


def main() -> None:
    ensure_dirs()
    fig, ax = plt.subplots(figsize=(16.5, 8.4))
    fig.patch.set_facecolor("#FAF9F6")
    ax.set_facecolor("#FAF9F6")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # Subtle architectural background blueprint grid (dot/line matrix)
    for gx in [i * 0.025 for i in range(1, 40)]:
        ax.axvline(gx, color="#ECE9E1", linewidth=0.45, zorder=0)
    for gy in [i * 0.04 for i in range(1, 25)]:
        ax.axhline(gy, color="#ECE9E1", linewidth=0.45, zorder=0)

    # Outer Stage Lanes (uniform top height so Warm Cache arrow travels cleanly below stage titles)
    draw_stage_lane(ax, 0.012, 0.025, 0.235, 0.955, "STAGE A: OFFLINE & INCREMENTAL INDEX", "#F4F6F9", "#8A9BB0", "#1F364D")
    draw_stage_lane(ax, 0.275, 0.025, 0.235, 0.955, "STAGE B: CACHE & DUAL-STATE ISOLATION", "#F3F6F4", "#819D8D", "#1E4635")
    draw_stage_lane(ax, 0.540, 0.025, 0.240, 0.955, "STAGE C: HYBRID GRAPH LOCALIZATION", "#F5F4F8", "#9294AF", "#2F3554")
    draw_stage_lane(ax, 0.808, 0.025, 0.180, 0.955, "STAGE D: AGENT MCP & SLM", "#F4F2EE", "#9E8D7B", "#3D2B1F")

    # Cards in Stage A (Left)
    draw_textured_card(
        ax, 0.026, 0.655, 0.207, 0.220,
        "1. Git + AST Parser",
        "git cat-file --batch\ntree-sitter-python spans\nSHA-256 body dedup",
        header_fc="#1F364D", body_fc="#F2F5F9", ec="#1F364D", hatch="...", hatch_color="#CBD5E1",
    )
    draw_textured_card(
        ax, 0.026, 0.355, 0.207, 0.220,
        "2. Hybrid Store",
        "FAISS IndexFlatIP (768-d)\nBM25Okapi lexical index\nSQLite commit lineage",
        header_fc="#2A4A6B", body_fc="#F2F5F9", ec="#2A4A6B", hatch="///", hatch_color="#CBD5E1",
    )
    draw_textured_card(
        ax, 0.026, 0.055, 0.207, 0.220,
        "3. 4-Axis Code Graph",
        "D1-D2 HIER + PageRank\nD3 CALLS / INHERITS / IMP\nD4 EVOLVES + CO_CHANGED",
        header_fc="#8C3B1A", body_fc="#FAF4EF", ec="#8C3B1A", hatch="xxx", hatch_color="#E2CFC2",
    )

    # Cards in Stage B (Middle-Left)
    draw_textured_card(
        ax, 0.289, 0.655, 0.207, 0.220,
        "4. Hot-Chunk Cache",
        "Tier-1 RAM LRU Cache\nTier-2 SQLite hit tracking\n47.8x speedup | 87.9% saved",
        header_fc="#224938", body_fc="#F1F7F4", ec="#224938", hatch="...", hatch_color="#C4DDD0",
    )
    draw_textured_card(
        ax, 0.289, 0.355, 0.207, 0.220,
        "5. Dual-State Router",
        "WORKING_TREE vs HEAD\nCURRENT | HISTORICAL\nDIFF | PRIOR Ordering",
        header_fc="#9A5B25", body_fc="#FAF6F0", ec="#9A5B25", hatch="///", hatch_color="#E6D7C3",
    )
    draw_textured_card(
        ax, 0.289, 0.055, 0.207, 0.220,
        "6. Working Overlay",
        "git status dirty tracking\nIsolated AST diff parser\nZero lineage pollution",
        header_fc="#224938", body_fc="#F1F7F4", ec="#224938", hatch="\\\\\\", hatch_color="#C4DDD0",
    )

    # Cards in Stage C (Middle-Right)
    draw_textured_card(
        ax, 0.555, 0.505, 0.210, 0.355,
        "7. Two-Stage Hier Loc",
        "Stage 1: File RRF + PR\n+ 1-hop IMPORTS priors\n\nStage 2: 0.72x Diversity\nDecay + D3-D4 Neighbors",
        header_fc="#343A5E", body_fc="#F3F4F9", ec="#343A5E", hatch="...", hatch_color="#CFD3E4",
    )
    draw_textured_card(
        ax, 0.555, 0.065, 0.210, 0.355,
        "8. Budget Packer",
        "tiktoken cl100k_base cap\nUnified git commit diffs\n+/- 3 surround context\nClass bloat pruning (>220)",
        header_fc="#523650", body_fc="#F8F3F7", ec="#523650", hatch="///", hatch_color="#DFD0DD",
    )

    # Card in Stage D (Right)
    draw_textured_card(
        ax, 0.822, 0.165, 0.152, 0.630,
        "9. 6-Tool MCP &\nLocal SLM",
        "> repo_outline\n> search\n> graph_neighborhood\n> impact_analysis\n> symbol_history\n> session_stats\n\nStdio JSON-RPC\n+ Ollama 4B SLMs",
        header_fc="#0F172A", body_fc="#1E293B", ec="#9A5B25", hatch="...", hatch_color="#475569", dark=True,
    )

    # Clean Edge-to-Edge Connectors routed cleanly through gutters (zero text/card overlap)
    # 1 -> 2, 2 -> 3
    draw_connector(ax, [(0.1295, 0.655), (0.1295, 0.575)], color="#1F364D")
    draw_connector(ax, [(0.1295, 0.355), (0.1295, 0.275)], color="#2A4A6B")

    # 2 -> 5 (hybrid retrieval feed)
    draw_connector(ax, [(0.233, 0.465), (0.289, 0.465)], color="#2A4A6B")

    # 5 -> 4 (cache lookup/store) & 5 -> 6 (dirty check shifted left of D1-D4 pill so zero overlap!)
    draw_connector(ax, [(0.3925, 0.575), (0.3925, 0.655)], color="#224938")
    draw_connector(ax, [(0.335, 0.355), (0.335, 0.275)], color="#9A5B25")

    # 3 -> 7 (4-axis graph signals routed cleanly through horizontal gutter y=0.315 & vertical gutter x=0.525)
    draw_connector(
        ax,
        [(0.233, 0.165), (0.258, 0.165), (0.258, 0.315), (0.525, 0.315), (0.525, 0.620), (0.555, 0.620)],
        color="#8C3B1A",
    )
    draw_label_pill(ax, 0.440, 0.315, "D1-D4 Graph Priors", color="#8C3B1A")

    # 4 -> 9 fast cache hit bypass cleanly along y=0.905 ABOVE cards & BELOW stage headers
    draw_connector(
        ax,
        [(0.496, 0.785), (0.525, 0.785), (0.525, 0.905), (0.898, 0.905), (0.898, 0.795)],
        color="#224938",
        dashed=True,
    )
    draw_label_pill(ax, 0.710, 0.905, "Warm Cache Hit (~40 ms)", color="#224938")

    # 5 -> 7 (routed query) & 6 -> 8 (working diffs)
    draw_connector(ax, [(0.496, 0.495), (0.525, 0.495), (0.525, 0.735), (0.555, 0.735)], color="#343A5E")
    draw_connector(ax, [(0.496, 0.165), (0.555, 0.165)], color="#224938")

    # 7 -> 8 (localized ranked spans)
    draw_connector(ax, [(0.660, 0.505), (0.660, 0.420)], color="#343A5E")

    # 7 -> 9 (graph/history/outline) & 8 -> 9 (packed budgeted context)
    draw_connector(ax, [(0.765, 0.680), (0.822, 0.585)], color="#343A5E", rad=-0.08)
    draw_connector(ax, [(0.765, 0.240), (0.822, 0.340)], color="#523650", rad=0.08)

    fig.tight_layout(pad=0.35)
    out_p = Path(FIGURES_DIR) / "architecture_flowchart.png"
    fig.savefig(out_p, dpi=300, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"Saved {out_p}")


if __name__ == "__main__":
    main()
