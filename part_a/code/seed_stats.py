"""Job 1(a): seed statistics for the four seeded methods, and a Region B convergence figure.

Reads results/bench_results.csv and results/traces/ only - nothing is re-run.

Two things are worth knowing about the numbers this produces.

* The traces record the *terminals-only* cost, which is what the search itself
  optimises; the junction polish runs afterwards and is not traced. So
  "seconds to best" is the time the search first reached its own best value,
  and it is measured on that series, not on the final cost.
* seconds_to_best is therefore time-to-stagnation, not time-to-quality. A run
  that settles early on a poor plan scores a small number: Region B tabu has the
  smallest median of all eight method-region pairs, 0.156 s, and also the worst
  hit rate. Read it alongside hit_best_known, never on its own.
* regionA/tabu has a sixth run at seed 11, added as a retry. Every other
  method has seeds 1-5, so the statistics below use seeds 1-5 throughout and
  the retry is reported separately; averaging six runs for one method and five
  for the others would not compare like with like.

Usage:  python seed_stats.py
"""
import csv
import statistics
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
TRACES = RES / "traces"
FIGS = RES / "figures"

SEEDS = [1, 2, 3, 4, 5]
METHODS = ["grasp", "sa", "tabu", "memetic"]
LABEL = {"grasp": "GRASP", "sa": "Simulated annealing", "tabu": "Tabu search",
         "memetic": "Memetic"}
# the project palette, as used by every other figure in results/figures
COLOUR = {"grasp": "#2a78d6", "sa": "#eb6834", "tabu": "#1baf7a", "memetic": "#eda100"}
BEST_KNOWN = {"regionA": 54.949206, "regionB": 260.014347}
SURFACE, INK, MUTED, GRID = "#fcfcfb", "#0b0b0b", "#a8a7a1", "#e6e5e1"
RC = {"figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
      "axes.edgecolor": MUTED, "axes.labelcolor": INK, "text.color": INK,
      "xtick.color": "#52514e", "ytick.color": "#52514e", "grid.color": GRID,
      "font.size": 10, "axes.titlesize": 12, "axes.spines.top": False,
      "axes.spines.right": False}


def bench():
    with open(RES / "bench_results.csv", newline="") as f:
        return list(csv.DictReader(f))


def trace(tag):
    """(times, best-so-far) for one run, as two parallel lists."""
    with open(TRACES / f"{tag}.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    t = [float(r["seconds"]) for r in rows]
    c = [float(r["best_terminals_only_cost"]) for r in rows]
    return t, c


def seconds_to_best(tag):
    """When the search first reached the best value it ever reached."""
    t, c = trace(tag)
    best = min(c)
    for ti, ci in zip(t, c):
        if ci <= best + 1e-9:
            return ti, best
    raise AssertionError(tag)


def main():
    rows = bench()
    by = {(r["region"], r["method"], r["seed"]): r for r in rows if r["seed"]}
    out = []
    for region in ("regionA", "regionB"):
        for m in METHODS:
            costs, times, detail = [], [], []
            for s in SEEDS:
                r = by[(region, m, str(s))]
                sec, term = seconds_to_best(r["tag"])
                cost = float(r["final_cost"])
                costs.append(cost)
                times.append(sec)
                detail.append((s, r, cost, term, sec))
            best, worst = min(costs), max(costs)
            mean = statistics.fmean(costs)
            sd = statistics.stdev(costs)          # sample standard deviation, n-1
            # against the best plan known for the region, not against this
            # method's own best, so the column compares methods with each other
            hits = sum(1 for c in costs if abs(c - BEST_KNOWN[region]) < 1e-9)
            for s, r, cost, term, sec in detail:
                out.append(dict(
                    row_type="run", region=region, method=m, seed=s,
                    budget_s=float(r["budget_s"]), final_cost=f"{cost:.6f}",
                    terminals_only_cost=f"{term:.6f}",
                    seconds_to_best=f"{sec:.3f}", search_s=r["search_s"],
                    polish_s=r["polish_s"], turbines=r["turbines"],
                    junctions=r["junctions"], check=r["check"],
                    hit_best_known="yes" if abs(cost - BEST_KNOWN[region]) < 1e-9 else "no",
                    best_cost="", mean_cost="", worst_cost="", stdev_cost="",
                    n_seeds="", seeds_hitting_best="", gap_to_best_known_pct=""))
            out.append(dict(
                row_type="summary", region=region, method=m, seed="1-5",
                budget_s=float(rows[0]["budget_s"] or 0) if False else float(by[(region, m, "1")]["budget_s"]),
                final_cost="", terminals_only_cost="", seconds_to_best=f"{statistics.median(times):.3f}",
                search_s="", polish_s="", turbines="", junctions="", check="",
                hit_best_known="",
                best_cost=f"{best:.6f}", mean_cost=f"{mean:.6f}", worst_cost=f"{worst:.6f}",
                stdev_cost=f"{sd:.6f}", n_seeds=len(costs), seeds_hitting_best=hits,
                gap_to_best_known_pct=f"{100 * (best - BEST_KNOWN[region]) / BEST_KNOWN[region]:.4f}"))

    # the regionA tabu retry, reported but not mixed into the statistics above
    if ("regionA", "tabu", "11") in by:
        r = by[("regionA", "tabu", "11")]
        sec, term = seconds_to_best(r["tag"])
        out.append(dict(row_type="retry (excluded from the summary)", region="regionA",
                        method="tabu", seed=11, budget_s=float(r["budget_s"]),
                        final_cost=f"{float(r['final_cost']):.6f}",
                        terminals_only_cost=f"{term:.6f}", seconds_to_best=f"{sec:.3f}",
                        search_s=r["search_s"], polish_s=r["polish_s"],
                        turbines=r["turbines"], junctions=r["junctions"], check=r["check"],
                        hit_best_known="yes" if abs(float(r["final_cost"]) - BEST_KNOWN["regionA"]) < 1e-9 else "no",
                        best_cost="", mean_cost="", worst_cost="", stdev_cost="",
                        n_seeds="", seeds_hitting_best="", gap_to_best_known_pct=""))

    path = RES / "seed_statistics.csv"
    with open(path, "w", newline="") as f:
        wr = csv.DictWriter(f, list(out[0]))
        wr.writeheader()
        wr.writerows(out)
    print(f"wrote {path.relative_to(HERE)}  ({len(out)} rows)")

    for r in out:
        if r["row_type"] == "summary":
            print(f"  {r['region']} {r['method']:<8} best {r['best_cost']}  mean {r['mean_cost']}  "
                  f"worst {r['worst_cost']}  sd {r['stdev_cost']}  "
                  f"hits {r['seeds_hitting_best']}/5  median t* {r['seconds_to_best']}s")
    return out


def figure(summaries):
    """Region B: median best-so-far against time, one line per method."""
    region = "regionB"
    rows = [r for r in bench() if r["region"] == region and r["seed"] in {str(s) for s in SEEDS}]
    budget = max(float(r["budget_s"]) for r in rows)
    grid = np.logspace(np.log10(0.05), np.log10(budget), 400)

    plt.rcParams.update(RC)
    fig, ax = plt.subplots(figsize=(9.2, 5.4))
    finals, tops = {}, []
    for m in METHODS:
        curves, starts = [], []
        for s in SEEDS:
            tag = f"{region}_{m}_s{s}"
            t, c = trace(tag)
            starts.append(t[0])
            run = np.full(grid.shape, np.nan)
            best = np.inf
            k = 0
            for i, g in enumerate(grid):
                while k < len(t) and t[k] <= g:
                    best = min(best, c[k]); k += 1
                run[i] = best if np.isfinite(best) else np.nan
            curves.append(run)
        # A median taken while some seeds have not yet reported is not a median
        # of five runs, and it can rise as slower seeds arrive with worse values
        # - which would draw a "best so far" curve going uphill. Start each line
        # where all five seeds have reported at least once.
        med = np.median(np.vstack(curves), axis=0)
        med[grid < max(starts)] = np.nan
        assert np.all(np.diff(med[~np.isnan(med)]) <= 1e-9), f"{m}: median is not non-increasing"
        finals[m] = np.nanmin(med)
        tops.append(np.nanmax(med))
        ax.plot(grid, med, color=COLOUR[m], lw=2.1, label=LABEL[m], zorder=4)

    bk = BEST_KNOWN[region]
    term_floor = min(finals.values())
    ax.axhline(bk, ls=":", lw=1.6, color=INK, zorder=3)
    ax.annotate(f"best known plan, {bk:.6f}\n(after the junction polish, which these curves predate)",
                xy=(budget, bk), xytext=(-8, 7), textcoords="offset points",
                ha="right", va="bottom", fontsize=8.5, color="#52514e")
    ax.axhline(term_floor, ls="--", lw=1.2, color=MUTED, zorder=3)
    ax.annotate(f"best cabling the search itself reaches, {term_floor:.6f}",
                xy=(0.06, term_floor), xytext=(0, -11), textcoords="offset points",
                ha="left", va="top", fontsize=8.5, color="#52514e")

    ax.set_xscale("log")
    ax.set_xlabel("seconds of search (log scale)")
    ax.set_ylabel("best cost so far, M EUR  (cabling before junction polish)")
    ax.set_xlim(0.05, budget * 1.02)
    hi = max(tops)
    ax.set_ylim(bk - 0.55, hi + 0.30 * (hi - bk))
    ax.grid(True, which="both", lw=0.6, alpha=0.65)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper right", ncols=2)
    ax.set_title("Region B: all four methods are within 1% of their own final answer inside 2.5 s;\n"
                 "only SA improves after that, and only by 0.42%, at 64 s of its 300 s budget",
                 loc="left", pad=12)
    fig.tight_layout()
    FIGS.mkdir(parents=True, exist_ok=True)
    p = FIGS / "convergence_regionB.png"
    fig.savefig(p, dpi=200)
    plt.close(fig)
    print(f"wrote {p.relative_to(HERE)}")


if __name__ == "__main__":
    figure(main())
