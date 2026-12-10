# Overnight run — report

**Run window:** Saturday 5 December 2026, 01:29:07 → 06:22:21 (4 h 53 m).
**Outcome:** 13 jobs, **13 OK, 0 crashes, 0 skipped**, 1 automatic retry (which passed).
**Scope:** this is the upper-bound track — finding cheap *feasible* plans. Lower bounds
are Peng's track and are only referenced here, not re-derived.

---

## 1. The headline: Region A is solved

The full supplied model, on the full graph, with no shrinking and no warm start,
closed Region A to proven optimality:

```
Gurobi 13.0.3: optimal solution; objective 54.94920619
Best objective 5.494920619450e+01, best bound 5.494920619450e+01, gap 0.0000%
27,714,600 simplex iterations | 128,442 branching nodes | 1,435.5 s
```

**The optimal cost for Region A is 54.949206 M EUR** (9 turbines, 2 junctions,
70.0864 GWh against a 70 GWh quota). The 3600 s budget was not needed — it
finished in 24 minutes.

Now put the benchmark beside it:

| Method | Best cost | Budget | Reached the optimum? |
|---|---|---|---|
| grasp | 54.949206 | 60 s | **yes, 5/5 seeds** |
| sa | 54.949206 | 60 s | **yes, 5/5 seeds** |
| memetic | 54.949206 | 60 s | **yes, 5/5 seeds** |
| tabu | 54.949206 | 60 s | yes, 1/6 seeds |
| knapsack | 54.960108 | 0.5 s | within 0.02% |
| nn_ls | 57.121814 | 0.2 s | no |
| nn | 58.176974 | 0.2 s | no |
| greedy | 60.420557 | 0.4 s | no |

Three independent metaheuristics found the optimum in **60 seconds**, on every
seed. Gurobi then spent **1,435 seconds and 128,442 branching nodes** proving
that nothing better exists.

This is not "our heuristic came close". The plans were compared point by point:
the GRASP plan and the proven-optimal plan are the **identical 14 points and
identical 13 cables**. The heuristic found the optimal plan itself; the MIP
supplied the certificate.

> A note on two numbers that look contradictory. The cable-polish job printed
> `54.94920454` and the proof printed `54.94920619`. These are the same plan.
> The difference is 1.7e-6 (3e-8 relative), which is the solver's internal
> floating-point objective in two differently-built models, and sits far inside
> the `mipgap=0.0001` tolerance. Recomputed from the untouched original data by
> `check_plan.py`, both are **54.949206** — cables 15.725823 + turbines 39.223383.

---

## 2. Region B: nothing beat the six-second answer

| | |
|---|---|
| Best plan found all night | **260.014347 M EUR** |
| Shape | 46 turbines, 9 junctions, 63 points, 62 cables, 301.0353 GWh |
| Found by | `nn_ls` — 0.52 s construction + 5.36 s junction polish |
| Also reached by | grasp 5/5 seeds, memetic 5/5, sa 4/5, tabu 1/5 (all at 300 s) |
| Best cable polish could do | **0.000000** improvement in 603 s |

`nn_ls` is a deterministic construction with a local-search sweep — no randomness,
no search budget. It produced in six seconds a plan that five hours of GRASP,
simulated annealing, tabu search and a memetic algorithm never improved on, and
that a 600-second Gurobi re-cabling over a 486-point, 117,855-cable network could
not better by a single euro.

`nn_ls`, `grasp` and `memetic` do not merely tie on cost — they return the
**identical plan** (same C, same L, same point set).

**Where the money goes.** Of the 260.014347, turbine build cost is 199.229284
(76.6%) and cable cost is 60.785063 (23.4%). This is why *which turbines* matters
far more than *how they are cabled*, and it explains why re-optimising the cabling
of a fixed turbine set buys nothing.

---

## 3. Bounds — read the labels

Bounds are the easiest thing to get wrong in this project, so each is labelled.

| Region | Upper bound (verified plan) | Lower bound | Validity of the bound | Gap |
|---|---|---|---|---|
| A | **54.949206** | **54.949206** | **FULL MODEL — proven** | **0.00%** |
| B | **260.014347** | 200.8204 | full model (knapsack/DP, earlier work) | ≤ 22.77% |

Gap convention: (UB − LB) / UB.

**Region A's earlier bound of 51.113 is now superseded** and should not be quoted
again. It was a valid full-model bound at the time, implying a gap of at most
6.98%; the 3600 s run replaced it with the exact answer.

**Small-model bounds — never valid for the full problem.** Every bound below came
from a *restricted* network built around a known plan. A restricted network has
fewer options, so its lower bound can sit above the true optimum of the full
problem. These are diagnostics about search quality, not bounds:

| Job | Network | Bound reported | Gap shown | Status |
|---|---|---|---|---|
| cable polish, regionB | 486 pts / 117,855 cables | 224.0510 | 13.83% | **SMALL-MODEL — do not quote** |
| Part B polish, regionB α=0 | 482 pts | 460.3627 | 33.31% | **SMALL-MODEL** |
| Part B polish, regionB α=0.25 | 482 pts | 400.2157 | 31.59% | **SMALL-MODEL** |
| Part B polish, regionB α=0.5 | 485 pts | 327.9784 | 31.35% | **SMALL-MODEL** |
| Part B polish, regionB α=0.75 | 488 pts | 276.1501 | 25.34% | **SMALL-MODEL** |
| Part B polish, regionB α=1 | 486 pts | 213.8731 | 17.75% | **SMALL-MODEL** |

The Region A Part B bounds in §4 *are* valid, because those runs used the full
Region A graph.

**The full Region B model still cannot be built on this machine.** Two earlier
attempts hit Gurobi error 10001 (out of memory) after ~450 s and ~337 s, with
presolve removing 0 rows and 0 columns from 4,028,654 variables — measured on
8 GB with VS Code and Claude Code running (memory ~90% used at launch). Nothing
overnight changed that; no full Region B model was attempted.

---

## 4. Part B — the cost / landscape trade-off

Objective: `alpha * cost + (1 - alpha) * landscape impact`, applied with no
normalisation. C and L below are always recomputed on the **true** scales from
the original data, never on the blended scale.

### Region A (full graph — these bounds are real)

| α | C (cost) | L (impact) | Objective | AMPL status | Bound | Gap |
|---|---|---|---|---|---|---|
| 0 | 59.956840 | 112.214367 | 112.214364 | **solved** | 112.214364 | **0.00%** |
| 0.25 | 59.956840 | 112.214367 | 99.149985 | **solved** | 99.149985 | **0.00%** |
| 0.5 | 57.767154 | 113.894732 | 85.830924 | **solved** | 85.830924 | **0.00%** |
| 0.75 | 57.137887 | 114.591261 | 71.501230 | limit | 69.237205 | 3.17% |
| 1 | 54.949206 | 132.254229 | 54.949206 | limit | 52.131173 | 5.13% |

### Region B (heuristic; the AMPL column is a restricted network)

| α | C (cost) | L (impact) | Objective | Turbines |
|---|---|---|---|---|
| 0 | 275.459275 | 690.286460 | 690.286460 | 47 |
| 0.25 | 263.259136 | 692.299606 | 585.039489 | 46 |
| 0.5 | 263.188361 | 692.348815 | 477.768588 | 46 |
| 0.75 | 260.274095 | 698.720297 | 369.885645 | 46 |
| 1 | 260.014347 | 699.033766 | 260.014347 | 46 |

### Two findings worth presenting

**The AMPL solver never beat the heuristic — at any alpha, in either region.**
All ten `improvement` entries in `summary_partb.csv` are 0.000000. Combined with
the three proven-optimal Region A rows, the heuristic's answers at α = 0, 0.25
and 0.5 are **proven optimal**, not merely good.

**The two regions have completely different trade-off economics.**

| | Region A | Region B |
|---|---|---|
| Extra cost to go from α=1 to α=0 | +5.007634 (+9.1%) | +15.444928 (+5.9%) |
| Impact removed | −20.039862 (−15.2%) | −8.747306 (−1.3%) |
| **Impact removed per M EUR spent** | **4.00** | **0.57** |

Landscape improvement in Region A is about **seven times cheaper** than in
Region B. In Region B you pay 15.4 M EUR to move the impact by barely 1% — a
poor trade that the plots make obvious. If the course expects a recommendation,
this is it: pursue the landscape objective in Region A, and in Region B accept
the cheap plan, because the impact barely responds.

Region A also yields only **4 distinct plans** across the 5 alphas (α=0 and
α=0.25 return the same plan); Region B yields 5.

---

## 5. What actually ran

| Job | Work | Start → end | Duration | Outcome |
|---|---|---|---|---|
| a | benchmark suite, both regions, 8 methods | 01:29:07 → 03:32:05 | 2 h 03 m | OK — 48 runs, 48 PASS |
| b | Part B heuristic, regionA, 5 α × 3 seeds, 60 s | 03:32:05 → 03:47:08 | 15 m | OK |
| b | Part B heuristic, regionB, 5 α × 3 seeds, 300 s | 03:47:08 → 05:03:31 | 1 h 16 m | OK |
| c | Part B AMPL, regionA, 5 α, 300 s | 05:03:31 → 05:20:47 | 17 m | OK |
| d | cable polish, regionA, 600 s | 05:20:47 → 05:21:11 | 24 s | OK — proved optimal in 21.7 s |
| d | cable polish, regionB, 600 s | 05:21:11 → 05:31:23 | 10 m | OK — no improvement |
| e | Part B AMPL polish, regionB, 5 α, 300 s | 05:31:23 → 05:57:22 | 26 m | OK |
| f | regionA baseline, 3600 s | 05:57:22 → 06:21:20 | 24 m | **OK — proven optimal** |
| g | retry queue | 06:21:20 → 06:22:21 | 1 m | OK |

The jobs ran strictly in sequence — one heavy job at a time, with no idle gaps.

### Retries and failures — the complete list

- **1 retry fired.** `regionA_tabu` seed 1 returned 57.008911, more than 1% worse
  than that method's best, so the retry policy reran it with seed 11. Result
  55.348949, PASS. Still not the optimum — tabu is genuinely the weakest of the
  four metaheuristics here, reaching the optimum on only 1 of 6 seeds.
- **0 crashes.** No job exited non-zero.
- **0 CHECK FAIL rows.** All 48 benchmark runs and all 30 Part B runs passed
  their validity check.
- **0 skipped jobs.** Every `pick_best.py` lookup found a passing plan.
- The 08:00 deadline was never reached; the queue finished at 06:22:21.

### Final results vs tests vs extended budgets

- **Final results** (quote these): the benchmark suite (regionA 60 s, regionB
  300 s), the Part B heuristic runs, and the Part B AMPL runs on regionA at 300 s.
- **Extended-budget runs** (label the budget when quoting): regionA baseline at
  3600 s, both cable-polish runs at 600 s, the five Part B polish runs at 300 s.
  These used larger budgets than the benchmark and are not comparable to it.
- **Tests, not results** (do not quote): everything in `results/runs/smoketest/`,
  which is the Phase-1 shakedown of each script before launch.

---

## 6. Independent verification

Every headline plan was re-checked by `check_plan.py`, which uses **neither AMPL
nor `project_helpers.py`**. It re-reads the exported CSVs, looks every cable up
in the untouched original data file, and recomputes the cost from scratch.

| Plan | Recomputed C | Recomputed L | Verdict |
|---|---|---|---|
| regionA_base3600 (proven optimal) | 54.949206 | 132.254229 | PASS |
| regionA_grasp_s1_polished | 54.949206 | 132.254229 | PASS |
| regionA_grasp_s1 | 54.949206 | 132.254229 | PASS |
| regionB_nn_ls | 260.014347 | 699.033766 | PASS |
| regionB_grasp_s1 | 260.014347 | 699.033766 | PASS |
| regionB_memetic_s1 | 260.014347 | 699.033766 | PASS |
| regionA_pb_a00_s1 | 59.956840 | 112.214367 | PASS |
| regionB_pb_a00_s1 | 275.459275 | 690.286460 | PASS |

Nothing in this report rests on a plan that failed validation.

---

## 7. Figures

In `results/figures/`.

| File | Shows |
|---|---|
| `fig1_methods_regionA.png` | every Region A run against the proven optimum |
| `fig1_methods_regionB.png` | every Region B run against the best known plan |
| `fig2_convergence_regionB.png` | best cost over time; `nn_ls` arrives in 0.5 s |
| `fig3_partb_tradeoff.png` | cost vs landscape impact, labelled by α, both regions |
| `fig4_map_regionA_cost.png` | the proven-optimal Region A plan |
| `fig5_map_regionA_alpha0.png` | the lowest-impact Region A plan (α=0) |
| `fig6_map_regionB_cost.png` | the cheapest Region B plan found |
| `fig7_map_regionB_alpha0.png` | the lowest-impact Region B plan (α=0) |

### The maps are exact, which was not expected

The data gives cable *costs*, not coordinates, so positions were recovered by
classical MDS on the cost matrix of the non-substation points (cost ÷ 1.3 = km),
with each substation then placed by least squares after removing the fixed +2.8
connection charge.

The reconstruction is exact to machine precision:

| Region | MDS stress | Worst substation residual |
|---|---|---|
| A | 1.8e-15 | 1.3e-10 km |
| B | 4.4e-16 | 4.2e-15 km |

That is a result in its own right, and it confirms the cost model: both
instances are **exactly planar**, every inter-point cable costs exactly
`1.3 × straight-line km`, and every substation connection costs exactly
`2.8 + 1.3 × km`. The maps are the true layouts, up to rotation, reflection and
translation — only orientation and absolute position are arbitrary.

The maps read better for it. In Region B the 19 rejected turbines are almost
entirely one remote cluster far from any substation — the model is declining to
run long cable to distant turbines, which is exactly the behaviour the
formulation should produce.

Existing zero-cost grid links between substations are not drawn, per the brief.
That is why substations can appear unconnected on the maps; they are joined to
each other by the existing grid.

---

## 8. Known defects and caveats

**Fixed tonight.** `run_partb_ampl.solve_one()` built its result row but the CSV
append lived in `__main__`, so the five Region B Part B polish runs — which call
`solve_one()` as a library from `partb_polish.py` — wrote their plan files and
their `_summary.json` but **never reached `partb_ampl_results.csv`**. No data was
lost. The append now lives in `append_row()` inside `solve_one()`, every caller
gets it, and the five missing rows were backfilled from their JSONs
(`partb_ampl_results.csv.bak` holds the pre-backfill file).

**Still outstanding — `shrink.py` free-link accounting.** Zero-cost grid links are
charged against each point's k-cheapest budget, which leaves every Region B
substation only 3 real cables. The corrected rule (free links kept on top of k)
would give 874 / 1,752 / 8,717 / 17,450 cables instead of the current
868 / 1,752 / 8,661 / 17,394. The `_k*` instances have **not** been rebuilt.
**This affects no result in this report** — every overnight job used either the
full region data or a network built by `cable_polish.py` / `partb_polish.py`,
which already use the corrected rule. It only matters if the `_k*` instances are
quoted again.

**Cosmetic — job logs are UTF-16.** PowerShell's `*>>` redirection default. They
look double-spaced in a UTF-8 reader. The CSVs are written by Python and are
clean.

**Seeded results are from 5 seeds, not a large sample.** Where a method shows
"all equal" across seeds, that is 5 runs agreeing, not a proof of robustness.

**`benchmark.py` was transferred onto this machine at the start of the run**, so
these are reproductions of previously-previewed numbers, and the Phase-1 smoke
test matched that preview exactly before the queue launched.

---

## 9. Where this leaves the project

- **Region A is finished.** Optimal cost 54.949206, proven, with a verified plan
  and a heuristic that reaches it in 60 seconds. There is no remaining gap to
  close and no further bound work to do.
- **Region B is bracketed at [200.8204, 260.014347]**, a gap of at most 22.77%.
  Closing it further is lower-bound work, which is Peng's track — the upper bound
  resisted five hours of attack from four metaheuristics and two Gurobi polish
  passes.
- **Part B is complete for both regions**, with three proven-optimal points on
  Region A and a clear, defensible recommendation from the trade-off ratios.

### On the turbine count

Across every passing Region B plan the count lands in a narrow band — 45, 46 or
47 turbines, with the best plans at 46. The count is nearly settled; **which**
turbines are built is the real lever, because on the terminals-only network the
cable cost of a fixed turbine set is exactly its minimum spanning tree. That is
also why the junction polish is cheap and why re-optimising cabling alone
achieves nothing.

### Suggested next steps

1. Nothing further is required for Region A.
2. For Region B, the remaining value is in the lower bound, not the upper.
3. If more upper-bound effort is wanted anyway, the honest finding to report is
   the negative one: four metaheuristics, five seeds each, 300 s apiece, plus a
   600 s exact re-cabling, all converged on the same plan a 6-second
   deterministic construction already had.

---

*Generated by `summarize.py` and `figures.py`; tables from
`results/summary_benchmark.csv` and `results/summary_partb.csv`.*
