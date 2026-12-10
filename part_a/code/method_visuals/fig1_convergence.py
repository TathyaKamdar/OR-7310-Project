"""Figure 1: convergence of the seeded metaheuristics, both regions.

The y axis is the best TERMINALS-ONLY cost, which is what the traces record,
i.e. the cost before the junction polish. The polished value each run ends on
is drawn as a separate open marker so the two are never confused.
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mv_common import (BEST_KNOWN, COLOUR, DETERMINISTIC, GRID, INK, INK2,
                       LABEL, MARKER, MUTED, RC, SEEDED, SURFACE,
                       TERMINALS_ONLY_OPTIMUM, bench_rows, machine_str, save,
                       step_at, trace)

plt.rcParams.update(RC)
FLOOR = 0.005          # a log axis cannot show t = 0; faster runs are drawn here
BOX = dict(facecolor=SURFACE, edgecolor="none", alpha=0.88, pad=1.6)


def panel(ax, region, rows):
    budget = max(r["search_s"] for r in rows if r["method"] in SEEDED)
    grid = np.logspace(np.log10(FLOOR), np.log10(budget), 300)
    ceiling = []        # the worst value any drawn line or marker reaches

    for m in SEEDED:
        runs = [r for r in rows if r["method"] == m]
        curves = []
        for r in runs:
            t, c = trace(r["tag"])
            if not t:
                continue
            ax.step(np.maximum(t, FLOOR), c, where="post", color=COLOUR[m],
                    alpha=0.25, linewidth=1.0, zorder=2)
            ceiling.append(max(c))
            curves.append(step_at(t, c, grid))
        if curves:
            with warnings.catch_warnings():     # columns before the first seed
                warnings.simplefilter("ignore", RuntimeWarning)
                med = np.nanmedian(np.vstack(curves), axis=0)
            ax.step(grid, med, where="post", color=COLOUR[m], linewidth=2.4,
                    zorder=4, label=LABEL[m])
        # where each run actually ended, after the junction polish
        for r in runs:
            ax.plot(r["search_s"], r["final_cost"], marker=MARKER[m],
                    markersize=7, markerfacecolor="none",
                    markeredgecolor=COLOUR[m], markeredgewidth=1.5, zorder=6)

    for m in DETERMINISTIC:
        for r in [x for x in rows if x["method"] == m]:
            ax.plot(max(r["search_s"], FLOOR), r["terminals_only_cost"],
                    marker=MARKER[m], markersize=9, color=COLOUR[m],
                    markeredgecolor=SURFACE, markeredgewidth=1.0, zorder=5,
                    linestyle="none", label=LABEL[m])

    best = BEST_KNOWN[region]
    pre = TERMINALS_ONLY_OPTIMUM.get(region)
    if pre is None:
        pre = min(r["terminals_only_cost"] for r in rows)

    # dotted = what this axis can reach, solid = what the plan is finally worth.
    # The labels sit on opposite sides of their own lines so they never collide.
    ax.axhline(pre, color=MUTED, linewidth=1.3, linestyle=(0, (2, 2)), zorder=3)
    ax.annotate(f"best on this axis (before polish)  {pre:.6f}",
                xy=(1, pre), xycoords=("axes fraction", "data"),
                xytext=(-4, 5), textcoords="offset points",
                ha="right", va="bottom", fontsize=10.5, color=INK2,
                zorder=7, bbox=BOX)
    ax.axhline(best, color=INK, linewidth=1.3, zorder=3)
    ax.annotate(f"{'proven optimum' if region == 'regionA' else 'best known'}"
                f" after polish  {best:.6f}",
                xy=(1, best), xycoords=("axes fraction", "data"),
                xytext=(-4, -6), textcoords="offset points",
                ha="right", va="top", fontsize=10.5, color=INK,
                zorder=7, bbox=BOX)

    ax.set_xscale("log")
    ax.set_xlabel("seconds of search (log scale)")
    # every plotted value is inside the axes: nothing is silently clipped
    hi = max(max(ceiling), max(r["terminals_only_cost"] for r in rows))
    lo = min(best, pre)
    ax.set_ylim(lo - 0.09 * (hi - lo), hi + 0.04 * (hi - lo))
    ax.set_title(f"{region}", loc="left")


def main():
    rows_all = {r: bench_rows(r) for r in ("regionA", "regionB")}
    fig, axes = plt.subplots(1, 2, figsize=(14.5, 6.2))
    for ax, region in zip(axes, ("regionA", "regionB")):
        panel(ax, region, rows_all[region])
    axes[0].set_ylabel("best cost before junction polish, million EUR\n(lower is better)")

    handles = [Line2D([], [], color=COLOUR[m], linewidth=2.4, label=LABEL[m])
               for m in SEEDED]
    handles += [Line2D([], [], color=COLOUR[m], marker=MARKER[m], linestyle="none",
                       markersize=9, label=LABEL[m]) for m in DETERMINISTIC]
    handles += [
        Line2D([], [], color=MUTED, linewidth=1.0, alpha=0.5,
               label="individual seed"),
        Line2D([], [], color=INK2, marker="o", linestyle="none", markersize=7,
               markerfacecolor="none", markeredgewidth=1.5,
               label="final cost after polish"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=5, frameon=False,
               bbox_to_anchor=(0.5, -0.02))
    fig.suptitle("GRASP, SA and Memetic reach the best plan on every seed; Tabu does not",
                 x=0.055, ha="left", fontsize=16)
    fig.text(0.055, 0.915, "bold line = median over 5 seeds; machine M1; "
                           f"a log axis cannot show t = 0, so anything faster "
                           f"than {FLOOR*1000:g} ms is drawn at {FLOOR*1000:g} ms",
             ha="left", fontsize=11, color=INK2)
    fig.tight_layout(rect=(0, 0.07, 1, 0.90))
    save(fig, "fig1_convergence")
    plt.close(fig)
    print(f"  machine {machine_str()}")


if __name__ == "__main__":
    main()
