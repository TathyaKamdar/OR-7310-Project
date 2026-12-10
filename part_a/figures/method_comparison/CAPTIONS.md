# Method-comparison figures: captions

One fixed colour per method across every figure:
GRASP `#2a78d6`, SA `#eb6834`, Tabu `#1baf7a`, Memetic `#eda100`,
NN `#a8a7a1`, NN + LS `#52514e`, Greedy `#6250d6`, Knapsack DP `#b0468c`.

Every figure is saved as PNG (200 dpi) and SVG. On every cost axis, lower is
better. All timings are from **machine M1**.

Costs are in million EUR. The benchmark budget was 60 s per seed on regionA and
300 s per seed on regionB; the five-seed comparisons use seeds 1-5 and exclude
retries and smoke tests.

---

### fig1_convergence
**Takeaway:** GRASP, SA and Memetic reach the best plan on every seed; Tabu does not.
Two panels, one per region. The y axis is the best **terminals-only** cost, which
is what the traces record, i.e. the value before the junction polish. Each seed is
a faint step line, the bold line is the median over the five seeds, and the open
marker at the end of each run is that run's **final polished** cost, so the two
quantities are never mixed. Deterministic methods are single markers at their
runtime. Dotted line: best cost reachable on this axis (regionA 55.125824, the
terminals-only optimum; regionB 261.655090). Solid line: the best cost after
polish (regionA 54.949206, proven optimal; regionB 260.014347, best known).
*Source:* `results/bench_results.csv`, `results/traces/*.csv`. Machine M1.

### fig2_robustness
**Takeaway:** GRASP and Memetic hit the best plan on every seed; SA misses once, Tabu misses eight times.
One dot per run, final cost after the junction polish, with the row label giving
`hits best: k/n`. The vertical line is the best value known for the region. The
thin bar behind a row spans that method's worst-to-best spread. Deterministic
methods appear as a single dot, labelled `k/1`.
*Source:* `results/bench_results.csv`. Machine M1.

### fig3_time_to_best
**Takeaway:** GRASP and Memetic reach the best cost in about two seconds; SA and Tabu take far longer, when they get there at all.
For each seeded method, the time at which each seed **first** reached the region's
best terminals-only value. Bar = median over the seeds that reached it, dots =
individual seeds, log time axis. The shaded band is the range of the four
deterministic construction runtimes. The right-hand column counts the seeds that
never reached the value, so a median built on one seed is never read as a
five-seed result.
*Source:* `results/traces/*.csv` for the times, `results/bench_results.csv` for
the runtimes. Machine M1.

### fig4_pipeline
**Takeaway:** only the turbine choice is heuristic; the cabling step is exact, and every plan is re-scored on the full data before it counts.
A diagram, no data: choose turbines (8 methods) -> cables by MST (exact for the
chosen turbines) -> junction polish (Y-splits) -> optional exact re-cabling
(AMPL + Gurobi) -> independent check on the full data -> verified plan. Under the
boxes, the Region B example: 261.655 (turbines + MST) -> 260.014 (after the
junction polish), a saving of 1.641 or 0.63%.
*Source:* `results/bench_results.csv` for the two Region B numbers. Machine M1.

### fig5_maps_regionB
**Takeaway:** SA and GRASP pick exactly the same 46 turbines; NN and Greedy differ by a handful of sites and pay for it.
Four plans on identical axes: NN, Greedy, SA (best seed) and GRASP (best seed,
the reference). Turbines that differ from the GRASP plan are marked in two
colours, added (filled violet) and dropped (hollow magenta). Panel titles give
method, final polished cost and turbine count. Free grid links between
substations are not drawn; they already exist and cost nothing. Positions are
recovered by the same classical-MDS method as `figures.py`.
*Source:* `results/plans/*_nodes.csv`, `*_edges.csv`, `results/bench_results.csv`.
Machine M1.

### fig5_maps_regionA
**Takeaway:** the best Region A plan builds 9 turbines and 2 junctions; every construction builds 10 turbines and no junction.
As above, for NN, Greedy, NN + LS and GRASP (reference). Region A's three
substations sit far apart in the recovered layout, so the panels look sparse;
the axes cover every site in the instance and nothing is clipped.
*Source:* `results/plans/*_nodes.csv`, `*_edges.csv`, `results/bench_results.csv`.
Machine M1.

### fig6_sa_regionA, fig6_sa_regionB
**Takeaway:** the cooling schedule is doing the work: uphill moves are common while the temperature is high and almost stop once it is low.
Three stacked panels sharing the time axis, no dual axes: (a) current cost (thin)
and best cost so far (bold), (b) temperature on a log axis, (c) the share of
worse moves accepted in each logging window. From an **illustrative logged run**
produced by `scripts/sa_logged.py`, a copy of `benchmark.py`'s `sa()` with
logging added and the same parameters (T0 = 2.0, Tend = 0.005, move mix
0.70 swap / 0.15 drop / 0.15 add): regionA 60 s seed 1, regionB 120 s seed 1.
Both runs were polished and checked (check PASS, full-data check PASS). These
runs are **not** mixed into the benchmark tables.
*Source:* `method_visuals/data/sa_log_<region>.csv`, `sa_run_<region>.json`.
Machine M1.

---

`RECONCILIATION.md` in this folder lists every number shown on a figure beside
the value in `results/bench_results.csv`.
