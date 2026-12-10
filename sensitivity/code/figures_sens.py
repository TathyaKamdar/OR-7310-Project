"""Build the sensitivity figures from the result CSVs.

Usage:
    python figures_sens.py

Outputs PNGs to sensitivity/figures/.
"""
import csv
import sys
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import BASE_QUOTA, FIGURES, RESULTS

SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK2 = "#52514e"
MUTED = "#a8a7a1"
GRID = "#e6e5e1"
S1C, S2C, S3C, S4C = "#2a78d6", "#eb6834", "#1baf7a", "#eda100"

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
    "savefig.facecolor": SURFACE, "font.size": 9,
    "text.color": INK, "axes.labelcolor": INK2, "axes.edgecolor": GRID,
    "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "grid.linestyle": "-", "axes.axisbelow": True,
    "figure.dpi": 160, "savefig.bbox": "tight",
})


def rows(name):
    p = RESULTS / name
    return list(csv.DictReader(open(p, newline=""))) if p.is_file() else []


def num(x, d=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def title(ax, main, sub=None):
    # The subtitle is offset in points, not axes fractions, so a tall axes does
    # not collapse the gap between it and the title.
    ax.set_title(main, loc="left", fontsize=11, color=INK, pad=20 if sub else 6)
    if sub:
        ax.annotate(sub, xy=(0, 1), xycoords="axes fraction",
                    xytext=(0, 6), textcoords="offset points",
                    fontsize=8.5, color=INK2, va="bottom", ha="left")


def fig_s1():
    """Cost against quota, with the buffer zone shaded and the bound drawn."""
    panels = [(r, rows(f"s1_quota_{r}.csv")) for r in ("regionA", "regionB")]
    panels = [(r, d) for r, d in panels if d]
    if not panels:
        return
    fig, axes = plt.subplots(1, len(panels), figsize=(4.6 * len(panels), 4.4),
                             squeeze=False)
    for ax, (region, data) in zip(axes[0], panels):
        best = {}
        for r in data:
            # cheapest verified plan at this quota level, over every method run
            if r["check"] != "PASS" or r["full_data_check"] != "PASS":
                continue
            m = num(r["multiplier"])
            c = num(r["cost_million_EUR"])
            if m not in best or c < best[m]["c"]:
                best[m] = dict(c=c, t=r["turbines"], lb=num(r["lower_bound"]))
        ms = sorted(best)
        if not ms:
            continue
        x = [m * 100 for m in ms]
        y = [best[m]["c"] for m in ms]
        lb = [best[m]["lb"] for m in ms]

        ax.axvspan(100, 110, color=S4C, alpha=0.10, zorder=0)
        # y in axes coordinates, so the label sits at the top whatever the data
        ax.text(105, 0.985, "safety buffer", transform=ax.get_xaxis_transform(),
                fontsize=8, color=INK2, ha="center", va="top")
        ax.step(x, y, where="post", color=S1C, linewidth=1.9, zorder=3,
                label="best plan cost")
        ax.scatter(x, y, s=30, color=S1C, edgecolor=SURFACE, linewidth=1.1, zorder=4)
        ax.step(x, lb, where="post", color=MUTED, linewidth=1.4, zorder=2,
                label="knapsack lower bound")
        for xi, yi, m in zip(x, y, ms):
            ax.annotate(best[m]["t"], (xi, yi), textcoords="offset points",
                        xytext=(0, 8), ha="center", fontsize=7.5, color=INK2)
        ax.set_xlabel("quota, % of the base quota")
        ax.set_ylabel("plan cost, million EUR" if region == panels[0][0] else "")
        title(ax, region, f"base quota {BASE_QUOTA[region]:g} GWh; "
                          f"number above each point = turbines built")
        ax.legend(frameon=False, fontsize=8, loc="upper left")
    fig.suptitle("S1: what a higher quota costs", x=0.06, ha="left",
                 fontsize=11.5, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(FIGURES / "s1_cost_vs_quota.png")
    plt.close(fig)
    print("  s1_cost_vs_quota.png")


def fig_s2():
    """Spare energy against yield drop, per plan."""
    data = rows("s2_fragility.csv")
    if not data:
        return
    regions = sorted({r["region"] for r in data})
    fig, axes = plt.subplots(1, len(regions), figsize=(4.8 * len(regions), 4.4),
                             squeeze=False)
    colors = [S1C, S2C, S3C, S4C, "#6250d6"]
    for ax, region in zip(axes[0], regions):
        sub = [r for r in data if r["region"] == region]
        plans = []
        for r in sub:
            if r["plan"] not in plans:
                plans.append(r["plan"])
        Q0 = BASE_QUOTA[region]
        for i, plan in enumerate(plans):
            pts = sorted([r for r in sub if r["plan"] == plan],
                         key=lambda r: num(r["yield_drop_pct"]))
            x = [num(r["yield_drop_pct"]) for r in pts]
            y = [num(r["energy_after_drop_GWh"]) - Q0 for r in pts]
            ax.plot(x, y, color=colors[i % len(colors)], linewidth=1.8,
                    marker="o", markersize=4, markeredgecolor=SURFACE,
                    markeredgewidth=0.8, label=plan, zorder=3)
        ax.axhline(0, color=INK, linewidth=1.2, zorder=2)
        ax.text(ax.get_xlim()[1], 0, " quota met exactly", fontsize=8,
                color=INK2, va="bottom", ha="right")
        ax.set_xlabel("yield drop applied to every turbine, %")
        ax.set_ylabel("spare energy above the original quota, GWh"
                      if region == regions[0] else "")
        title(ax, region, f"original quota {Q0:g} GWh; below the line the plan fails")
        ax.legend(frameon=False, fontsize=8, loc="lower left")
    fig.suptitle("S2: how much yield shortfall each plan survives", x=0.06,
                 ha="left", fontsize=11.5, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(FIGURES / "s2_fragility.png")
    plt.close(fig)
    print("  s2_fragility.png")


def fig_s2_mc():
    """Probability of meeting the quota under random yields."""
    data = rows("s2_random_yield.csv")
    if not data:
        return
    regions = sorted({r["region"] for r in data})
    fig, axes = plt.subplots(1, len(regions), figsize=(4.8 * len(regions), 4.0),
                             squeeze=False)
    for ax, region in zip(axes[0], regions):
        sub = [r for r in data if r["region"] == region]
        plans, sigmas = [], sorted({num(r["sigma_pct"]) for r in sub})
        for r in sub:
            if r["plan"] not in plans:
                plans.append(r["plan"])
        width = 0.8 / max(len(sigmas), 1)
        for j, sig in enumerate(sigmas):
            vals = []
            for plan in plans:
                m = [r for r in sub if r["plan"] == plan and num(r["sigma_pct"]) == sig]
                vals.append(num(m[0]["prob_meets_original_quota"]) if m else 0.0)
            xs = np.arange(len(plans)) + j * width - 0.4 + width / 2
            ax.bar(xs, vals, width=width * 0.9,
                   color=[S1C, S2C][j % 2], label=f"sigma {sig:g}%", zorder=3)
        ax.set_xticks(np.arange(len(plans)))
        ax.set_xticklabels(plans, fontsize=8, rotation=20, ha="right")
        ax.set_ylim(0, 1.05)
        ax.set_ylabel("P(energy >= original quota)" if region == regions[0] else "")
        title(ax, region, "independent Normal(1, sigma) yield factor per turbine")
    # The bars span the full height, so no in-axes corner is free for a legend
    # and the subtitle occupies the strip just above. One figure-level legend
    # below both panels, shared.
    h, lab = axes[0][0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=2, frameon=False, fontsize=8.5,
               bbox_to_anchor=(0.5, 0.0))
    fig.suptitle("S2 optional: probability of meeting the quota under random yields",
                 x=0.06, ha="left", fontsize=11.5, color=INK)
    fig.tight_layout(rect=(0, 0.05, 1, 0.93))
    fig.savefig(FIGURES / "s2_random_yield.png")
    plt.close(fig)
    print("  s2_random_yield.png")


def fig_s3(region):
    """Turbine-by-k stability grid with a summary table panel."""
    data = rows(f"s3_visibility_{region}.csv")
    if not data:
        return
    data = sorted(data, key=lambda r: num(r["k"]))
    ks = [num(r["k"]) for r in data]
    sets = [set(int(t) for t in r["turbine_ids"].split()) for r in data]
    allt = sorted(set().union(*sets)) if sets else []
    if not allt:
        return

    # Turbines built in every plan carry no signal about k; on region B they are
    # 35 of 55 rows and swamp the ones that move. They are counted in the
    # subtitle instead of drawn.
    always = [t for t in allt if all(t in st for st in sets)]
    shown = [t for t in allt if t not in always] or allt

    M = np.zeros((len(shown), len(ks)))
    for j, st in enumerate(sets):
        for i, t in enumerate(shown):
            M[i, j] = 1.0 if t in st else 0.0

    height = max(3.4, 0.26 * len(shown) + 1.9)
    fig, (ax, axt) = plt.subplots(1, 2, figsize=(9.6, height),
                                  gridspec_kw={"width_ratios": [1, 0.95]})
    ax.grid(visible=False)
    cmap = matplotlib.colors.ListedColormap([SURFACE, S1C])
    ax.imshow(M, cmap=cmap, aspect="auto", vmin=0, vmax=1,
              extent=(-0.5, len(ks) - 0.5, len(shown) - 0.5, -0.5))
    for i in range(len(shown) + 1):
        ax.axhline(i - 0.5, color=GRID, linewidth=0.7)
    for j in range(len(ks) + 1):
        ax.axvline(j - 0.5, color=GRID, linewidth=0.7)
    ax.set_xticks(range(len(ks)))
    ax.set_xticklabels([f"k={k:g}" for k in ks], fontsize=9)
    ax.set_yticks(range(len(shown)))
    ax.set_yticklabels(shown, fontsize=7.5)
    ax.set_ylabel("turbine id")
    sub = (f"{len(allt)} turbines appear in at least one plan; "
           f"{len(always)} appear in all")
    if always and shown is not allt:
        sub += f" and are not drawn; the {len(shown)} below are the ones that move"
    title(ax, f"{region}: which turbines survive a heavier visibility weight", sub)
    ax.legend(handles=[
        Line2D([], [], marker="s", linestyle="none", markerfacecolor=S1C,
               markeredgecolor=GRID, markersize=9, label="built"),
        Line2D([], [], marker="s", linestyle="none", markerfacecolor=SURFACE,
               markeredgecolor=GRID, markersize=9, label="not built")],
        frameon=False, fontsize=8.5, ncol=2, loc="upper center",
        bbox_to_anchor=(0.5, -0.06 - 22.0 / (72 * height)))

    # A monospaced block rather than a matplotlib table: table cells do not
    # clip, so a header wider than its column silently overlaps its neighbour.
    axt.axis("off")
    head = f"{'k':>4} {'alpha':>6} {'cost':>10} {'impact L':>9} {'turb':>5} {'km':>7}"
    body = [f"{num(r['k']):>4g} {num(r['alpha_chosen']):>6g} "
            f"{num(r['cost_million_EUR']):>10.4f} {num(r['L_true']):>9.3f} "
            f"{int(r['turbines']):>5d} {num(r['cable_km'], 0):>7.2f}"
            for r in data]
    axt.text(0.02, 0.97, f"budget C <= {num(data[0]['budget_cost']):.6f}",
             transform=axt.transAxes, fontsize=9.5, color=INK2, va="top")
    axt.text(0.02, 0.86, head, transform=axt.transAxes, family="monospace",
             fontsize=9, color=INK, va="top", fontweight="bold")
    axt.axhline(0.825, xmin=0.02, xmax=0.78, color=GRID, linewidth=0.9)
    axt.text(0.02, 0.79, "\n".join(body), transform=axt.transAxes,
             family="monospace", fontsize=9, color=INK, va="top",
             linespacing=1.8)

    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(FIGURES / f"s3_stability_{region}.png")
    plt.close(fig)
    print(f"  s3_stability_{region}.png")


if __name__ == "__main__":
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig_s1()
    fig_s2()
    fig_s2_mc()
    for r in ("regionA", "regionB"):
        fig_s3(r)
    print(f"figures -> {FIGURES}")
