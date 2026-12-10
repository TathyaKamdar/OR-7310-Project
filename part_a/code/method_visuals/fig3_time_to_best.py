"""Figure 3: how long each seed took to first reach the region's best
terminals-only value, with the deterministic runtimes for comparison."""
import sys
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mv_common import (COLOUR, DETERMINISTIC, GRID, INK, INK2, LABEL, MARKER,
                       MUTED, RC, SEEDED, SURFACE, bench_rows, save, trace)

plt.rcParams.update(RC)
TOL = 1e-6
FLOOR = 0.005


def fmt_runtime(seconds):
    """How a runtime is printed on this figure. bench_results.csv rounds to
    1/100 s, so anything faster than that is shown as "<0.01 s" rather than as
    a floored number that would not match the table."""
    return "<0.01 s" if seconds < 0.005 else f"{seconds:.2f} s"


def time_to(tag, target):
    """First time the trace reached the target, or None."""
    t, c = trace(tag)
    for ti, ci in zip(t, c):
        if ci <= target + TOL:
            return max(ti, FLOOR)
    return None


def panel(ax, axn, region):
    rows = bench_rows(region)
    target = min(r["terminals_only_cost"] for r in rows)
    reached, missed = {}, {}
    for m in SEEDED:
        ts = []
        for r in [x for x in rows if x["method"] == m]:
            ts.append((r["seed_i"], time_to(r["tag"], target)))
        reached[m] = [t for _, t in ts if t is not None]
        missed[m] = [s for s, t in ts if t is None]

    xs = np.arange(len(SEEDED))
    for i, m in enumerate(SEEDED):
        got = reached[m]
        if got:
            med = float(np.median(got))
            ax.bar(i, med, width=0.6, color=COLOUR[m], alpha=0.30,
                   edgecolor=COLOUR[m], linewidth=1.2, zorder=2)
            j = np.linspace(-0.17, 0.17, len(got)) if len(got) > 1 else [0.0]
            for t, dx in zip(got, j):
                ax.plot(i + dx, t, marker=MARKER[m], markersize=8, color=COLOUR[m],
                        markeredgecolor=SURFACE, markeredgewidth=1.0,
                        linestyle="none", zorder=4)
            ax.annotate(f"median {med:.1f}s  ({len(got)}/5 seeds)",
                        xy=(i, med), xytext=(0, 8),
                        textcoords="offset points", ha="center", fontsize=10.5,
                        color=INK2,
                        zorder=6,
                        bbox=dict(facecolor=SURFACE, edgecolor="none",
                                  alpha=0.92, pad=1.8))
    # the deterministic constructions, as a band, so the gap is visible and not
    # only stated in words
    det = [r["search_s"] for r in rows if r["method"] in DETERMINISTIC]
    ax.axhspan(max(min(det), FLOOR), max(det), color=MUTED, alpha=0.22, zorder=1)
    ax.annotate(f"the four deterministic constructions finish here "
                f"({fmt_runtime(min(det))} to {fmt_runtime(max(det))})",
                xy=(1, max(det)), xycoords=("axes fraction", "data"),
                xytext=(-6, 5), textcoords="offset points", ha="right",
                va="bottom", fontsize=10.5, color=INK2, zorder=6,
                bbox=dict(facecolor=SURFACE, edgecolor="none", alpha=0.92,
                          pad=1.8))

    ax.set_xticks(xs)
    ax.set_xticklabels([LABEL[m] for m in SEEDED])
    ax.set_yscale("log")
    ax.set_ylabel(f"seconds to first reach {target:.6f}\n(log scale, lower is better)")
    ax.set_title(f"{region}: time to the best pre-polish cost", loc="left")

    # a separate column for the seeds that never got there; every method is
    # listed, so a zero row reads as "all five seeds reached it"
    axn.set_title("seeds that never reached it", loc="left", fontsize=12)
    n_m = len(SEEDED)
    for idx, m in enumerate(SEEDED):
        i = n_m - 1 - idx                      # same top-to-bottom order as the
        n = len(missed[m])                     # left panel reads left-to-right
        if n:
            axn.barh(i, n, height=0.55, color=COLOUR[m], alpha=0.35,
                     edgecolor=COLOUR[m], linewidth=1.2, zorder=2)
        axn.text(n + 0.08, i, f"{n}/5", va="center", fontsize=11,
                 color=INK2 if n else MUTED, zorder=3)
    axn.set_yticks(range(n_m))
    axn.set_yticklabels([LABEL[m] for m in reversed(SEEDED)])
    axn.set_ylim(-0.7, n_m - 0.3)
    axn.set_xlim(0, 5.6)
    axn.set_xticks(range(6))
    axn.set_xlabel("seeds (out of 5)")
    axn.grid(axis="y", visible=False)


def main():
    fig, axes = plt.subplots(2, 2, figsize=(14.5, 9.4),
                             gridspec_kw={"width_ratios": [2.6, 1]})
    for row, region in zip(axes, ("regionA", "regionB")):
        panel(row[0], row[1], region)

    # deterministic runtimes, for scale
    note = []
    for region in ("regionA", "regionB"):
        rows = bench_rows(region)
        bits = [f"{LABEL[m]} {fmt_runtime([r['search_s'] for r in rows if r['method'] == m][0])}"
                for m in DETERMINISTIC]
        note.append(f"{region} deterministic runtimes: " + ", ".join(bits))
    fig.suptitle("GRASP and Memetic reach the best cost in about two seconds; "
                 "SA and Tabu take far longer, when they get there at all",
                 x=0.045, ha="left", fontsize=16)
    fig.text(0.045, 0.935, note[0] + "    |    " + note[1] + "    |    machine M1",
             ha="left", fontsize=10.5, color=INK2)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    save(fig, "fig3_time_to_best")
    plt.close(fig)


if __name__ == "__main__":
    main()
