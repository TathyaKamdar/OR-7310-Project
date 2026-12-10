"""Build the Part B bounds table and figure from the team's official sources.

Official lower bound per region:
  regionA  AMPL quota_steiner_partB.mod on the FULL graph, 300 s per alpha
  regionB  Peng's LB3 with MST coefficient beta = 66/130 (= kappa = 33/65),
           machine M2, from peng/results/regionB_weighted_lower_bounds_summary.csv

Our blended knapsack (partb_lower_bounds.py) is kept as an independent
cross-check column: on regionB it reproduces Peng's LB2 column exactly, which
is what makes his stronger LB3 believable.

Writes results/partb_bounds_official.csv and
results/figures/fig8_partb_bounds.png (+ .svg). Reads only; it never touches an
existing result file.

Usage:
    python partb_bounds.py
"""
import csv
import re
import subprocess
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

BASE = Path(__file__).resolve().parent
RES = BASE / "results"
FIG = RES / "figures"
ALPHAS = [0.0, 0.25, 0.5, 0.75, 1.0]

SURFACE, INK, INK2, MUTED, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#a8a7a1", "#e6e5e1"
UB_C, LB_C, XC_C = "#2a78d6", "#1baf7a", "#eda100"

RC = {"figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
      "savefig.facecolor": SURFACE, "axes.edgecolor": MUTED,
      "axes.labelcolor": INK, "text.color": INK, "xtick.color": INK2,
      "ytick.color": INK2, "grid.color": GRID, "font.size": 12,
      "axes.titlesize": 14, "axes.grid": True, "axes.axisbelow": True,
      "figure.dpi": 200, "savefig.bbox": "tight"}


def rows(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def upper_bounds():
    """Our best blended objective per region and alpha, seed 1, check PASS."""
    out = {}
    for r in rows(RES / "partb" / "partb_results.csv"):
        if r["check"] != "PASS" or r["seed"] != "1":
            continue
        out[(r["region"], float(r["alpha"]))] = dict(
            obj=float(r["objective"]), C=float(r["C"]), L=float(r["L"]),
            turbines=int(r["turbines"]), junctions=int(r["junctions"]))
    return out


def official_regionA():
    out = {}
    for r in rows(RES / "partb" / "partb_ampl_results.csv"):
        if r["case"] != "regionA":
            continue
        out[float(r["alpha"])] = (float(r["small_model_bound"]), r["status"])
    return out


PENG_SUMMARY = "peng/results/regionB_weighted_lower_bounds_summary.csv"


def official_regionB():
    """Peng's LB3 (beta = 66/130), machine M2."""
    f = BASE / "peng" / "results" / "regionB_weighted_lower_bounds_summary.csv"
    if not f.is_file():
        sys.exit(f"cannot find {PENG_SUMMARY}.\n"
                 "Region B's official Part B lower bounds are Peng's LB3 and "
                 "are read from that file; none of his files are committed to "
                 "the repository, so drop his results/ folder in beside this "
                 "script before running it. The values themselves are recorded "
                 "in results/partb_bounds_official.csv and in the reports.")
    return {float(r["alpha"]): (float(r["LB3 (beta=66/130)"]), "bound")
            for r in rows(f)}


def peng_lb2_regionB():
    """Peng's LB2 column: what our knapsack must reproduce."""
    f = BASE / "peng" / "results" / "regionB_weighted_lower_bounds_summary.csv"
    return {float(r["alpha"]): float(r["LB2"]) for r in rows(f)}


def knapsack(region):
    """Our blended-knapsack bound, run fresh so the table cannot go stale."""
    o = subprocess.run([sys.executable, "-X", "utf8",
                        str(BASE / "partb_lower_bounds.py"), region],
                       capture_output=True, text=True, timeout=1800)
    o.check_returncode()
    return {float(m.group(1)): float(m.group(2)) for m in
            re.finditer(r"alpha\s+([0-9.]+)\s*:\s*lower bound\s+([0-9.]+)",
                        o.stdout)}


SOURCE = {
    "regionA": "AMPL quota_steiner_partB.mod on the FULL regionA graph, 300 s, machine M1",
    "regionB": "Peng LB3, beta = 66/130, FULL instance, machine M2",
}


SHORT = {"regionA": "AMPL on the full graph (M1)",
         "regionB": "Peng's LB3, beta = 66/130 (M2)"}


def build():
    ub = upper_bounds()
    off = {"regionA": official_regionA(), "regionB": official_regionB()}
    xc = {r: knapsack(r) for r in ("regionA", "regionB")}
    lb2 = peng_lb2_regionB()

    table = []
    for region in ("regionA", "regionB"):
        for a in ALPHAS:
            u = ub[(region, a)]
            bound, status = off[region][a]
            x = xc[region][a]
            match = ""
            if region == "regionB":
                match = "yes" if abs(x - lb2[a]) < 5e-5 else f"NO ({lb2[a]:.6f})"
            table.append(dict(
                region=region, alpha=f"{a:g}",
                upper_bound=f"{u['obj']:.6f}",
                cost_C=f"{u['C']:.6f}", impact_L=f"{u['L']:.6f}",
                official_lower_bound=f"{bound:.6f}",
                official_bound_source=SOURCE[region],
                official_status="proven" if status == "solved" else "bound",
                gap_pct=f"{(u['obj'] - bound) / u['obj'] * 100:.2f}",
                crosscheck_knapsack=f"{x:.6f}",
                crosscheck_matches_peng_LB2=match))

    cols = list(table[0])
    with open(RES / "partb_bounds_official.csv", "w", newline="",
              encoding="utf-8") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(table)
    print(f"  results/partb_bounds_official.csv ({len(table)} rows)")
    return table


def figure(table):
    plt.rcParams.update(RC)
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.6))
    for ax, region in zip(axes, ("regionA", "regionB")):
        sel = [t for t in table if t["region"] == region]
        x = np.arange(len(sel))
        ubv = [float(t["upper_bound"]) for t in sel]
        lbv = [float(t["official_lower_bound"]) for t in sel]
        xcv = [float(t["crosscheck_knapsack"]) for t in sel]

        ax.fill_between(x, lbv, ubv, color=UB_C, alpha=0.10, zorder=1)
        # the UB stroke is wider so that where the two coincide (region A,
        # alpha <= 0.5, gap 0) the blue still shows around the green
        ax.plot(x, ubv, color=UB_C, linewidth=4.0, marker="o", markersize=9,
                markeredgecolor=SURFACE, markeredgewidth=1.1, zorder=4)
        ax.plot(x, lbv, color=LB_C, linewidth=2.0, marker="s", markersize=6.5,
                markeredgecolor=SURFACE, markeredgewidth=1.0, zorder=5)
        ax.plot(x, xcv, color=XC_C, linewidth=1.6, linestyle=(0, (4, 2)),
                marker="D", markersize=6, markeredgecolor=SURFACE,
                markeredgewidth=0.9, zorder=3)

        for xi, u, l, t in zip(x, ubv, lbv, sel):
            ax.annotate(f"{t['gap_pct']}%", xy=(xi, (u + l) / 2),
                        ha="center", va="center", fontsize=11, color=INK,
                        zorder=6,
                        bbox=dict(facecolor=SURFACE, edgecolor="none",
                                  alpha=0.92, pad=1.8))

        ax.set_xticks(x)
        ax.set_xticklabels([t["alpha"] for t in sel])
        ax.set_xlabel("Part B weight alpha  (1 = pure cost, 0 = pure impact)")
        if region == "regionA":
            ax.set_ylabel("blended objective\n(lower is better)")
        ax.set_title(f"{region}  -  lower bound: {SHORT[region]}", loc="left",
                     fontsize=13)
        ax.margins(x=0.10, y=0.14)

    handles = [
        Line2D([], [], color=UB_C, linewidth=4.0, marker="o", markersize=9,
               label="our best plan (upper bound)"),
        Line2D([], [], color=LB_C, linewidth=2.0, marker="s", markersize=6.5,
               label="official lower bound"),
        Line2D([], [], color=XC_C, linewidth=1.6, linestyle=(0, (4, 2)),
               marker="D", markersize=6,
               label="our blended knapsack (cross-check)"),
    ]
    fig.legend(handles=handles, frameon=False, ncol=3, loc="lower center",
               bbox_to_anchor=(0.5, -0.03), fontsize=11.5)
    fig.suptitle("Part B: how much of the gap is still open", x=0.055,
                 ha="left", fontsize=16)
    fig.text(0.055, 0.905,
             "Label on each band is the remaining gap, (UB - LB) / UB. "
             "Region A bounds are ours (machine M1); Region B bounds are "
             "Peng's LB3 (machine M2).",
             ha="left", fontsize=11, color=INK2)
    fig.tight_layout(rect=(0, 0.055, 1, 0.885))
    for ext in ("png", "svg"):
        fig.savefig(FIG / f"fig8_partb_bounds.{ext}")
    plt.close(fig)
    print("  results/figures/fig8_partb_bounds.png + .svg")


if __name__ == "__main__":
    t = build()
    figure(t)
    for r in t:
        print(f"  {r['region']} a={r['alpha']:<4} UB {r['upper_bound']:>12} "
              f"LB {r['official_lower_bound']:>12} gap {r['gap_pct']:>5}%  "
              f"cross-check {r['crosscheck_knapsack']:>11} "
              f"matches Peng LB2: {r['crosscheck_matches_peng_LB2'] or 'n/a'}")
