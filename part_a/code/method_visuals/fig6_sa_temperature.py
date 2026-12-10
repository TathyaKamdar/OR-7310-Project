"""Figure 6: what the SA schedule actually does, from an instrumented run.

Reads data/sa_log_<region>.csv written by sa_logged.py. Three stacked panels
share the time axis; no dual axes anywhere. This is an illustrative logged run
and is deliberately kept out of the benchmark tables.
"""
import csv
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mv_common import (COLOUR, DATA, GRID, INK, INK2, MUTED, RC, SURFACE,
                       TERMINALS_ONLY_OPTIMUM, bench_rows, save)

plt.rcParams.update(RC)

SA = COLOUR["sa"]
COOL = "#2a78d6"
ACC = "#1baf7a"


def load(region):
    rows = list(csv.DictReader(open(DATA / f"sa_log_{region}.csv", newline="")))
    cols = {k: np.array([float(r[k]) for r in rows]) for k in rows[0]}
    meta = json.load(open(DATA / f"sa_run_{region}.json"))
    return cols, meta


def do_region(region):
    d, meta = load(region)
    t = d["seconds"]

    fig, axes = plt.subplots(3, 1, figsize=(11.6, 10.4), sharex=True,
                             gridspec_kw={"height_ratios": [1.5, 1.0, 1.0],
                                          "hspace": 0.16})
    a, b, c = axes

    # (a) cost
    a.plot(t, d["current_cost"], color=MUTED, linewidth=0.7, alpha=0.9,
           label="current cost (the walk)", zorder=2)
    a.plot(t, d["best_cost"], color=SA, linewidth=2.2, label="best cost so far",
           zorder=4)
    ref = min(r["terminals_only_cost"] for r in bench_rows(region))
    tag = ("terminals-only optimum" if region in TERMINALS_ONLY_OPTIMUM
           else "best terminals-only cost in the benchmark")
    a.axhline(ref, color=INK2, linestyle=":", linewidth=1.3, zorder=3)
    a.annotate(f"{tag}  {ref:.6f}", xy=(1, ref),
               xycoords=("axes fraction", "data"), xytext=(-5, 5),
               textcoords="offset points", va="bottom", ha="right",
               fontsize=10.5, color=INK2, zorder=6,
               bbox=dict(facecolor=SURFACE, edgecolor="none", alpha=0.9,
                         pad=1.6))
    a.set_ylabel("cost, million EUR\n(lower is better)", fontsize=12)
    a.legend(frameon=False, fontsize=11, loc="upper right")
    hi = np.percentile(d["current_cost"], 99.5)
    lo = d["best_cost"].min()
    a.set_ylim(lo - 0.04 * (hi - lo), hi + 0.08 * (hi - lo))
    a.set_title("(a) the search: current cost wanders, best cost ratchets down",
                fontsize=13, color=INK, loc="left", pad=6)

    # (b) temperature
    b.plot(t, d["temperature"], color=COOL, linewidth=2.0)
    b.set_yscale("log")
    b.set_ylabel("temperature\n(log scale)", fontsize=12)
    b.set_title("(b) the cooling schedule: geometric on wall-clock time, "
                "T0 = 2.0 down to 0.005", fontsize=13, color=INK, loc="left",
                pad=6)

    # (c) acceptance of worse moves
    c.plot(t, d["share_worse_accepted"], color=ACC, linewidth=0.8, alpha=0.45,
           zorder=2)
    w = max(5, len(t) // 120)
    sm = np.convolve(d["share_worse_accepted"], np.ones(w) / w, mode="same")
    sm[:w] = np.nan
    sm[-w:] = np.nan
    c.plot(t, sm, color=ACC, linewidth=2.2, zorder=3)
    c.set_ylim(-0.03, 1.03)
    c.set_ylabel("share of worse moves\naccepted", fontsize=12)
    c.set_xlabel("seconds of search (machine M1)", fontsize=12)
    c.set_title("(c) uphill moves are common while it is hot and almost stop "
                "when it is cold", fontsize=13, color=INK, loc="left", pad=6)

    for ax in axes:
        ax.set_facecolor(SURFACE)
        ax.grid(visible=True, color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    c.set_xlim(0, t[-1] * 1.005)

    fin = meta["final_cost_after_polish"]
    fig.suptitle(f"Simulated annealing on {region}: how the temperature drives "
                 f"the search", fontsize=17, color=INK, y=1 - 0.30 / 10.4)
    fig.text(0.5, 1 - 0.64 / 10.4,
             f"Illustrative logged run (seed {meta['seed']}, "
             f"{meta['budget_s']:.0f} s budget), not part of the benchmark "
             f"tables. Logged every {meta['log_every_evaluated']} evaluated "
             f"proposals. Machine M1.",
             ha="center", fontsize=11.5, color=INK2)
    fig.text(0.5, 0.018,
             f"Run ended at {meta['terminals_only_cost']:.6f} terminals-only, "
             f"{fin:.6f} after the junction polish "
             f"({meta['turbines']} turbines, {meta['junctions']} junctions); "
             f"check {meta['check']}, full-data check {meta['full_data_check']}.",
             ha="center", fontsize=11, color=INK2)
    fig.subplots_adjust(left=0.105, right=0.975, top=0.895, bottom=0.075)
    save(fig, f"fig6_sa_{region}")
    plt.close(fig)
    return meta


def main():
    for region in ("regionA", "regionB"):
        m = do_region(region)
        print(f"  {region}: {m['terminals_only_cost']:.6f} -> "
              f"{m['final_cost_after_polish']:.6f}, check {m['check']}, "
              f"full data {m['full_data_check']}")


if __name__ == "__main__":
    main()
