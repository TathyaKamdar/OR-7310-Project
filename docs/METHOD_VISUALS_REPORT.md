# Method-comparison visuals

Six figures that compare the eight upper-bound methods on the two instances,
plus one newly logged SA run. Nothing here changes an existing script, result
or figure; everything new lives under `provided materials/method_visuals/`.

* **Machine:** M1 (12th Gen Intel Core i5-1235U, 12 logical cores, 7.7 GB,
  Windows 11, Python 3.13.7). Every timing on every figure is from M1.
* **Data read (read-only):** `results/bench_results.csv`,
  `results/traces/<tag>.csv`, `results/plans/<tag>_nodes.csv` and `_edges.csv`,
  `datasets/<region>/<region>.dat`.
* **New computation:** only `scripts/sa_logged.py`, two runs, about 3.5 minutes.
* **Reference values:** regionA optimum 54.949206 (proven), regionA
  terminals-only optimum 55.125824, regionB best known 260.014347, regionB best
  terminals-only 261.655090, regionB best certified lower bound 228.944031
  (Peng's LB3, machine M2 -- shown nowhere in these figures, listed here only
  so the gap is not misread).
* **Seeds:** the five-seed comparisons use seeds 1-5 only. Retries and smoke
  tests are excluded.

---

## 1. The figures

| File | What it shows | One-line takeaway |
|---|---|---|
| `figures/fig1_convergence.png` / `.svg` | best terminals-only cost vs time, log time axis, both regions; faint per-seed step lines, bold median, deterministic markers, open markers for the final polished cost | GRASP, SA and Memetic reach the best plan on every seed; Tabu does not |
| `figures/fig2_robustness.png` / `.svg` | strip plot of the final polished cost, one dot per run, `hits best: k/n` per row | GRASP and Memetic hit the best plan on every seed; SA misses once, Tabu misses eight times |
| `figures/fig3_time_to_best.png` / `.svg` | time each seed first reached the region's best terminals-only value; median bar, seed dots, a separate column for seeds that never got there | GRASP and Memetic get there in about two seconds; SA and Tabu take far longer, when they get there at all |
| `figures/fig4_pipeline.png` / `.svg` | the solution pipeline as boxes and arrows, with the Region B example underneath | only the turbine choice is heuristic; the cabling step is exact and every plan is re-scored on the full data |
| `figures/fig5_maps_regionB.png` / `.svg` | 2x2 maps on identical axes: NN, Greedy, SA (best seed), GRASP (best seed), with turbines added/dropped vs GRASP highlighted | SA and GRASP pick exactly the same 46 turbines; NN and Greedy differ by a handful of sites and pay for it |
| `figures/fig5_maps_regionA.png` / `.svg` | the same for NN, Greedy, NN + LS, GRASP | the best Region A plan builds 9 turbines and 2 junctions; every construction builds 10 and no junction |
| `figures/fig6_sa_regionA.png` / `.svg`, `figures/fig6_sa_regionB.png` / `.svg` | three stacked panels sharing the time axis: cost, temperature, share of worse moves accepted | the cooling schedule is doing the work: uphill moves are common while hot and almost stop once cold |

Per-figure captions, with data source and takeaway, are in
`figures/CAPTIONS.md`. One fixed colour per method is used on every figure.
Every figure is PNG at 200 dpi plus SVG, fonts at 12 pt or larger, and every
cost axis says that lower is better.

### Scripts

| Script | Purpose |
|---|---|
| `scripts/mv_common.py` | palette, loaders, MDS geometry (the same routine as `figures.py`), full-data verification, PNG + SVG save |
| `scripts/sa_logged.py` | the only new computation: a copy of `benchmark.py`'s `sa()` with logging added |
| `scripts/fig1_convergence.py` ... `scripts/fig6_sa_temperature.py` | one script per figure |
| `scripts/reconcile.py` | rebuilds every displayed number and compares it with `bench_results.csv` |

---

## 2. Reconciliation

`scripts/reconcile.py` runs **102 checks, 0 FAIL**. The full table is in
`figures/RECONCILIATION.md` and `data/reconciliation.csv`. Summary:

| Group | Checks | Result |
|---|---|---|
| Reference lines (best cost before and after polish, both regions; the regionA optimum constants) | 6 | all match `bench_results.csv` |
| Per-method cheapest and dearest run (fig1, fig2) | 32 | pass-throughs: plotted straight from the table, no copy in between |
| `hits best: k/n` row labels (fig2) | 16 | recomputed from `final_cost`, all match |
| Median time-to-best and the never-reached counts (fig3) | 8 | recomputed from `results/traces/`; no `bench_results.csv` equivalent |
| Deterministic runtimes as printed (fig3) | 8 | match `search_s`, including the `<0.01 s` case |
| The Region B example on the pipeline diagram (fig4) | 4 | 261.655090 -> 260.014347, gain 1.641 = 0.63% |
| The eight map panels: cost, turbines, junctions drawn (fig5) | 24 | rebuilt from the plan files, all match the table |
| The two logged SA runs (fig6) | 4 | outside the benchmark by design, marked `n/a` |

Two honest notes about that table:

* The 32 "cheapest / dearest run" rows are **pass-throughs**, not independent
  checks. `fig1` and `fig2` plot those columns directly, so they cannot drift.
  They are listed because the brief asks for every number a reader can see.
  The checks that could actually fail are the hard-coded reference values, the
  map panels and the hit counts, and those are rebuilt from the plan files.
* Writing the reconciliation **found one real mismatch**: `fig3` printed the
  deterministic runtimes through the log-axis floor, so regionA NN appeared as
  `0.01 s` where `bench_results.csv` records `0.00 s`. The figure now prints
  `<0.01 s` for anything under the table's rounding, and `reconcile.py`
  compares the exact string the figure draws.

---

## 3. The logged SA runs

`scripts/sa_logged.py` is a copy of `benchmark.py`'s `sa()` with logging added.
`benchmark.py` is untouched. Same parameters as the benchmark: `T0 = 2.0`,
`Tend = 0.005`, geometric cooling on wall-clock time, move mix 0.70 swap /
0.15 drop / 0.15 add. Every 50 evaluated proposals it records time,
temperature, current cost, best cost, and the share of worse moves accepted in
that window. Each run is then given the junction polish, `benchmark.check`, and
an independent re-score against the untouched instance file.

| Region | Budget | Seed | Search | Polish | Evaluated proposals | Terminals-only | After polish | Turbines | Junctions | Energy GWh | check | full-data check |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| regionA | 60 s | 1 | 60.24 s | 0.62 s | 114,200 | 55.125824 | **54.949206** | 9 | 2 | 70.0864 | PASS | PASS |
| regionB | 120 s | 1 | 120.09 s | 16.72 s | 103,150 | 261.655090 | **260.014347** | 46 | 9 | 301.0353 | PASS | PASS |

Both runs landed exactly on the best value known for their region, and both
plans pass the independent check on the full data. The logs are in
`data/sa_log_<region>.csv` and the run records in `data/sa_run_<region>.json`,
each carrying the note *"illustrative logged run; not part of the benchmark
tables"*. **These two runs are not mixed into any benchmark table or any
five-seed comparison.** They appear only in `fig6`, which is labelled as an
illustrative logged run.

What the logs show. On regionA the share of worse moves accepted starts near
0.40, falls sharply at about 9.4 s -- exactly when the best cost reaches
55.125824 -- and is under 2% from about 22.7 s onward; the best cost never moves
again, so the last 50 s of the 60 s budget buy nothing. On regionB the
acceptance share is under 2% from about 22.8 s, and the best cost reaches
261.655090 at 22.8 s and stays there for the remaining 97 s. In both runs the
budget outlasts the useful part of the search by a wide margin.

---

## 4. Things that look odd, and what they are

1. **SA and GRASP return the identical plan on regionB.** The best SA seed and
   the best GRASP seed select exactly the same 46 turbines and the same 9
   junctions, which is why the SA panel of `fig5_maps_regionB` is marked
   "exactly the same turbines as the GRASP plan". Checked directly: the two
   plans have identical node sets and identical edge sets. This is not a
   copying bug, it is two independent searches converging on the same tree.
2. **A deterministic construction matches 300 s of search on regionB.**
   NN + LS finishes in 0.52 s at 260.014347, equal to the best known value and
   equal to what GRASP, SA and Memetic reach. On regionB the metaheuristics buy
   nothing over NN + LS except confidence.
3. **Knapsack DP lands 0.02% above the Region A optimum** (54.960108 vs
   54.949206) in 0.01 s. It ignores connectivity entirely, so this is luck on a
   22-site instance, not a property of the method; on regionB the same method is
   2.71% above.
4. **Tabu on regionA is bimodal.** Four of five seeds stop at 55.348949 and
   never move; one seed (seed 4) drops to 55.125824 after 35.7 s and then
   polishes to the optimum. The retry seed 11 also returned 55.348949, i.e. the
   same plateau as seeds 2, 3 and 5.
5. **The seed-11 retry is excluded from every figure.** The brief allowed it as
   a separately marked extra dot; it would have landed exactly on top of three
   existing dots (55.348949) and added nothing, so it is left out and recorded
   here instead.
6. **The logged runs are not re-runs of the benchmark runs, and should not be
   read as such.** On regionA the logged run reached 55.125824 at 9.41 s where
   benchmark SA seed 1 reached it at 7.84 s: logging costs time inside the loop,
   so the two are not iteration-for-iteration identical even at the same seed
   and budget. On regionB the two are not comparable at all -- the logged run
   was given 120 s and the benchmark run 300 s, and SA cools on wall-clock time,
   so the shorter run cools faster and converged sooner (22.8 s against 56.6 s).
   Both still ended on the same cost. This is why the logged runs are kept out
   of the benchmark tables.
7. **Logging interval.** The log fires every 50 *evaluated* proposals, not every
   50 loop passes: a pass that proposes an infeasible move returns before any
   cost is computed, and counting those would make the acceptance share depend
   on how often the move generator fails. The deviation is noted in the script.
8. **Region A maps look sparse.** The three Region A substations sit far from
   the turbine cluster in the recovered MDS layout, so the 2x2 panels have a lot
   of empty space. The axes cover every site in the instance; nothing is
   clipped, and only one substation carries a built cable (the others are
   reached by the free grid links, which are deliberately not drawn).
9. **`fig1`'s y axis is the pre-polish cost, `fig2`'s is the final cost.** They
   are different quantities and are labelled as such on every axis. On `fig1`
   both reference lines are drawn, dotted for the pre-polish best and solid for
   the polished best, because the traces can never reach the solid line.

---

## 5. Where these files are in the repository

Every path above is relative to `provided materials/method_visuals/`. The
repository is organised by project part and has no top-level `code/` or
`figures/`, so the brief's `code/method_visuals/` and
`figures/method_comparison/` map onto Part A, which is where the upper-bound
method comparison belongs:

| Working tree | Repository |
|---|---|
| `method_visuals/scripts/*.py` | `part_a/code/method_visuals/` |
| `method_visuals/figures/*.png`, `*.svg`, `CAPTIONS.md`, `RECONCILIATION.md` | `part_a/figures/method_comparison/` |
| `method_visuals/data/*.csv`, `*.json` | `part_a/results/method_visuals/` |
| `method_visuals/VISUALS_REPORT.md` | `docs/METHOD_VISUALS_REPORT.md` |

`sync_repo.py` performs this copy; `data/sa_runs.log` (console output only) is
not copied.

---

## 6. What was not done

* No existing script, result or figure was modified. `benchmark.py` and
  `check_plan.py` were read only.
* The full Region B AMPL model was not run; the pipeline diagram marks the
  exact re-cabling step as optional and says so.
* Only one heavy job ran at a time: the two SA runs ran in sequence.
