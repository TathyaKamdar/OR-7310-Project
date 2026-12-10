"""Figure 2: spread of the final polished cost across seeds, both regions.

One dot per run. The reference line is the best value known for the region, so
a method that sits on the line found the best plan on that seed.
"""
import sys
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mv_common import (BEST_KNOWN, COLOUR, INK, INK2, LABEL, MARKER, METHODS,
                       MUTED, RC, SEEDED, SURFACE, bench_rows, save, write_csv)

plt.rcParams.update(RC)
TOL = 1e-6
ORDER = list(reversed(METHODS))


def panel(ax, region, first, audit):
    rows = bench_rows(region)
    best = BEST_KNOWN[region]

    for i, m in enumerate(ORDER):
        runs = sorted([r for r in rows if r["method"] == m],
                      key=lambda r: r["seed_i"] or 0)
        costs = [r["final_cost"] for r in runs]
        seeded = m in SEEDED
        jitter = np.linspace(-0.15, 0.15, len(costs)) if len(costs) > 1 else [0.0]
        if seeded and len(costs) > 1 and max(costs) - min(costs) > TOL:
            ax.plot([min(costs), max(costs)], [i, i], color=COLOUR[m],
                    linewidth=1.2, alpha=0.40, zorder=3)
        for c, j in zip(costs, jitter):
            ax.plot(c, i + j, marker=MARKER[m], markersize=8 if seeded else 10,
                    color=COLOUR[m], markeredgecolor=SURFACE, markeredgewidth=1.0,
                    linestyle="none", zorder=4)
        hits = sum(1 for c in costs if abs(c - best) < TOL)
        note = f"hits best: {hits}/{len(costs)}"
        ax.annotate(note, xy=(1, i), xycoords=("axes fraction", "data"),
                    xytext=(-6, 0), textcoords="offset points", ha="right",
                    va="center", fontsize=11, color=INK2)
        audit.append(dict(region=region, method=m, runs=len(costs), hits=hits,
                          best_cost=f"{min(costs):.6f}",
                          worst_cost=f"{max(costs):.6f}",
                          worst_gap_pct=f"{(max(costs) - best) / best * 100:.3f}"))

    ax.axvline(best, color=INK, linewidth=1.3, zorder=2)
    ax.annotate(f"best known  {best:.6f}", xy=(best, 1), xycoords=("data", "axes fraction"),
                xytext=(5, -5), textcoords="offset points", ha="left", va="top",
                fontsize=10.5, color=INK,
                bbox=dict(facecolor=SURFACE, edgecolor="none", alpha=0.9, pad=1.6))
    ax.set_yticks(range(len(ORDER)))
    ax.set_yticklabels([LABEL[m] for m in ORDER] if first else [""] * len(ORDER))
    ax.set_xlabel("final cost after junction polish, million EUR\n(lower is better)")
    ax.set_title(region, loc="left")
    ax.grid(axis="y", visible=False)
    ax.margins(x=0.06, y=0.07)
    lo, hi = ax.get_xlim()
    ax.set_xlim(lo, hi + 0.30 * (hi - lo))     # a clear column for the row notes


def main():
    audit = []
    fig, axes = plt.subplots(1, 2, figsize=(15.0, 6.6))
    for k, (ax, region) in enumerate(zip(axes, ("regionA", "regionB"))):
        panel(ax, region, k == 0, audit)
    fig.suptitle("GRASP and Memetic hit the best plan on every seed; "
                 "SA misses once, Tabu misses eight times",
                 x=0.035, ha="left", fontsize=16)
    fig.text(0.035, 0.912, "one dot per run (5 seeds per randomised method, "
                           "retries excluded); machine M1",
             ha="left", fontsize=11, color=INK2)
    fig.tight_layout(rect=(0, 0, 1, 0.885))
    save(fig, "fig2_robustness")
    plt.close(fig)
    write_csv(Path(__file__).resolve().parent.parent / "data" / "fig2_hits.csv",
              ["region", "method", "runs", "hits", "best_cost", "worst_cost",
               "worst_gap_pct"], audit)
    for r in audit:
        print("  " + " | ".join(str(v) for v in r.values()))


if __name__ == "__main__":
    main()
