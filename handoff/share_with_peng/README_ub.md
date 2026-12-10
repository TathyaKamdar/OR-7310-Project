# `share_with_peng/` — upper bounds and Part B

Our half of OR 7310: **upper bounds** (cheap feasible plans) and **Part B**
(cost vs landscape impact). Peng's half is the lower bounds.

Everything here was produced by the overnight run of 5 December 2026 and
repackaged on 6 December 2026. **No experiment was rerun during packaging** and
nothing in the project's `results/` was modified — this folder is a copy.

---

## Naming convention

| | |
|---|---|
| `*_ub.*`, `*_ub_*.*` | **ours** (upper bound / Part B) |
| everything else | Peng's names, left untouched |

The two sets can be dropped into one folder without a single collision.

### The letter α — read this before merging

Peng's `lower_bounds.py` uses `alpha` for the **MST coefficient** in his bound.
Part B uses `alpha` for the **cost/impact weight** in `α·cost + (1−α)·impact`.

Throughout this folder, Peng's quantity is called **κ (kappa)** and `alpha`
always means the Part B weight. His LB3 uses **κ = 33/65**, which his weighted
summary writes as **β = 66/130** — the same value. If you merge code, rename one
of the two — they are different things.

---

## Three things that differ from the packaging brief

Please read these before merging; each one is visible in the shipped files.
(A fourth, the missing Part B lower-bound script, has since been resolved — see
"Part B lower bounds" below.)

1. **Peng's files were missing when this folder was first built; they have since
   arrived.** His results now sit in `peng/results/` and his bounds are read
   from them rather than quoted: Region B's official Part B lower bounds are his
   **LB3 (β = 66/130)**, machine M2, one per α. The layout of
   `upper_bound_main.ipynb` still follows the brief's description of
   `main.ipynb` rather than the file itself, and its bound cell reads
   `regionB_lower_bounds.json` when present and falls back to the quoted
   228.944031 otherwise — the cell prints which one it used.

2. **`results/regionA_edges.csv` in the project is ours, not Peng's.** Its
   companion `regionA_summary.json` shows `status: "limit"`, objective
   `54.94940282091681`, `time_limit: 300` — our own 300-second baseline run. The
   brief expected our GRASP plan to match it exactly; **it does not**, and it
   should not:

   | | edges | nodes | objective |
   |---|---|---|---|
   | our GRASP plan | 13 | 14 | 54.949206 |
   | `results/regionA_edges.csv` | 14 | 15 | 54.949403 |

   The 300 s baseline run stopped at the time limit with one extra junction
   (node 58) and a slightly worse cost. Our GRASP plan matches the **proven
   optimum** (`regionA_base3600`) instead, which is the stronger claim. The
   comparison is printed by `package_for_peng.py`.

3. **`model_load_seconds` was measured at packaging time**, because
   `benchmark.py` never recorded it. It is the time to load the instance and
   build the dense cost matrix. It is **re-measured every time
   `package_for_peng.py` runs**, so it moves between rebuilds — Region B has
   come out anywhere between 9 s and 18 s on machine M1, depending on what else
   the laptop was doing. The value in each summary JSON is the one from that
   rebuild; treat it as an order of magnitude, not a benchmark. Every other
   timing comes from the original run.

---

## Part B lower bounds

Every one of the ten Part B rows now carries a **valid full-instance** lower
bound. The two regions use different sources, and both are real bounds for the
real problem — no restricted networks are involved.

**Region A — AMPL on the full graph.** `quota_steiner_partB.mod` solved on the
complete Region A instance, 300 s per α. Three of the five closed completely:

| α | bound | status |
|---|---|---|
| 0 | 112.214364 | **proven** (gap 0.0000%) |
| 0.25 | 99.149985 | **proven** |
| 0.5 | 85.830924 | **proven** |
| 0.75 | 69.237205 | bound only, gap 3.17% |
| 1 | 52.131173 | bound only, gap 5.13% |

**Region B — Peng's LB3, machine M2.** These are now the official Region B Part B
lower bounds, one per α, from
`peng/results/regionB_weighted_lower_bounds_summary.csv`. The MST coefficient is
written **β = 66/130** in that file; it is the same quantity this report calls
**κ**, and 66/130 is the same value as 33/65.

| α | our best plan | **LB3 (β = 66/130)** | gap | our knapsack (cross-check) |
|---|---|---|---|---|
| 0 | 690.286460 | **524.787371** | **23.98%** | 398.3527 |
| 0.25 | 585.039489 | **451.638080** | **22.80%** | 350.0573 |
| 0.5 | 477.768588 | **378.488429** | **20.78%** | 300.6497 |
| 0.75 | 369.885645 | **305.259784** | **17.47%** | 250.7901 |
| 1 | 260.014347 | **228.944031** | **11.95%** | 200.8204 |

`gap` is `(UB − LB) / UB`. Timings on M2: 43 s at α = 0 rising to 496 s at α = 1.

**Our blended knapsack is kept as a cross-check, not as the bound.**
`partb_lower_bounds.py` computes an exact knapsack over turbine cost plus each
turbine's cheapest incident blended cable, with energies rounded **up** so the
value can only ever be an underestimate. Every one of its five Region B values
reproduces Peng's own **LB2** column exactly, to all printed digits — which is
the reason to trust his much stronger LB3. It is carried as the
`crosscheck_lower_bound` column in `partb_summary_ub.csv` and in
`results/partb_bounds_official.csv`.

**The same script also runs on Region A** (α = 0 → 80.3596, …, α = 1 → 39.8156),
but every value is weaker than the AMPL bound above, so Region A uses AMPL and
the knapsack is the cross-check there too.

**One table, one figure.** `results/partb_bounds_official.csv` is the single
Part B bounds table — upper bound, official lower bound and source, gap, and the
cross-check — and `results/figures/fig8_partb_bounds.png` plots it. Both are
rebuilt by `python partb_bounds.py`.

---

## Files

### Best plans (Part A)

| File | What |
|---|---|
| `results/regionA_ub_summary.json` | our best Region A plan, Peng's keys + our extras |
| `results/regionB_ub_summary.json` | our best Region B plan, same format |
| `results/regionA_ub_edges.csv` | `u, v, cost_million_EUR` |
| `results/regionA_ub_nodes.csv` | `node_id, cost_million_EUR` |
| `results/regionB_ub_edges.csv` / `_nodes.csv` | same columns |

`status` is `"heuristic"` in both: the plans come from GRASP, not from a solver
proof. `best_bound` is the best **certified** lower bound the team has, so
`relative_gap` is a real team gap, not a solver gap.

Extra keys beyond Peng's: `method`, `seed`, `budget_seconds`, `search_seconds`,
`polish_seconds`, `junctions_used`, `bound_source`, `machine`.

### Benchmark

| File | What |
|---|---|
| `results/benchmark_runs_ub.csv` | every run — 49 rows, all PASS |
| `results/benchmark_summary_ub.csv` | best / mean / worst / spread per region and method, PASS counts, mean seconds |

### Part B

| File | What |
|---|---|
| `results/partb_summary_ub.csv` | 10 rows: region, α, C, L, blended objective, turbines, junctions, status, official lower bound, bound source, gap, **cross-check knapsack bound and its source** |
| `results/partb_<region>_a###_ub_summary.json` | one per region and α, Peng's key style |
| `results/partb_<region>_a###_ub_edges.csv` / `_nodes.csv` | the matching plans |

α is encoded in the filename as `a000, a025, a050, a075, a100` for
α = 0, 0.25, 0.5, 0.75, 1.

In these JSONs, `objective_million_EUR` is the **blended** objective, with
`cost_million_EUR` (C) and `landscape_impact` (L) alongside it on their true
scales.

### Bounds and figures

| File | What |
|---|---|
| `results/combined_bounds_ub.csv` | baseline on each machine, our UB, best certified LB, gap |
| `results/figures/*.png` | 8 figures |
| `upper_bound_main.ipynb` | executed, outputs saved |

### Code

`code/` holds only what is needed to reproduce the numbers: `load_data.py`,
`benchmark.py`, `check_plan.py`, `partb.py`, `partb_lower_bounds.py`,
`figures.py`, `summarize.py`.
No datasets, logs, smoke tests, licence files or `results_backup/`.

`datasets/` is **not** shipped. The one notebook cell that reruns GRASP needs it,
so run the notebook from inside a project checkout; it finds `datasets/`
automatically and skips that cell with a message if it cannot.

---

## The headline numbers

| Region | Our best UB | Best certified LB | Gap | Source of the LB |
|---|---|---|---|---|
| A | **54.949206** | **54.949206** | **0.00%** | Gurobi proof, gap 0.0000% (M1) |
| B | **260.014347** | 228.944031 | **11.95%** | Peng LB3, κ = 33/65 = β = 66/130 (M2) |

Machine M1 and machine M2 are described in `MACHINES.md`. The Region B gap is a
**team** gap across two machines, not a solver gap from one run.

Peng's own plans were re-checked here against the full original data with
`check_plan.py --dir peng/results`: Region A **54.949206 PASS**, and his exported
plan is node-for-node and edge-for-edge **identical** to our optimal plan;
Region B **826.561598 PASS**, valid but far above our 260.014347, so it does not
change any upper bound.

**Region A is closed.** The full `quota_steiner.mod` on the full graph solved to
`gap 0.0000%` in 1435.5 s of a 3600 s limit (27,714,600 simplex iterations,
128,442 branching nodes). GRASP reaches the same 54.949206 in 60 seconds — and
the reproducibility cell in the notebook shows it does so in **10 seconds**.

The GRASP plan and the proven-optimal plan use the **same 14 points and the same
9 turbines**, and differ in exactly one edge: which of two **zero-cost** grid
links ties the substations together. Cable totals are identical to 14 decimal
places.

**Region B** was not improved by anything we threw at it. 260.014347 was found by
`nn_ls` in about 6 seconds, then matched — not beaten — by GRASP (5/5 seeds),
memetic (5/5), SA (4/5) and tabu (1/5) at 300 s each, and by a 600-second Gurobi
re-cabling over a 486-point network that improved it by **0.000000**.

---

## How to reproduce each number

All on the machine recorded in the `machine` key of each summary JSON:
**12th Gen Intel Core i5-1235U (10 cores / 12 logical), 7.7 GB RAM,
Windows 11 10.0.26300, Python 3.13.7, Gurobi 13.0.3** (Gurobi only for the AMPL
runs; the shipped plans are heuristic and use no solver).

Run from a project checkout (one with `datasets/`):

```bash
# our Region A plan, 54.949206      (shipped as regionA_ub_*)
python benchmark.py --region regionA --method grasp --seconds 60 --seed 1

# our Region B plan, 260.014347     (shipped as regionB_ub_*)
python benchmark.py --region regionB --method grasp --seconds 300 --seed 1

# the whole benchmark table (both regions, 8 methods, 5 seeds on the seeded ones)
python benchmark.py --suite overnight

# Part B, all five alphas, seed 1 is the one shipped
python partb.py --region regionA --seconds 60  --seeds 1,2,3
python partb.py --region regionB --seconds 300 --seeds 1,2,3

# Part B lower bounds, Region A (AMPL on the full graph)
python run_partb_ampl.py --case regionA --alphas 0,0.25,0.5,0.75,1 --time 300

# Part B lower bounds, Region B: Peng's LB3 on machine M2, read from
# peng/results/regionB_weighted_lower_bounds_summary.csv (not re-run here)

# our independent cross-check of those bounds (exact knapsack, full instance)
python partb_lower_bounds.py regionB

# the single Part B bounds table and its figure
python partb_bounds.py

# re-check Peng's own exported plans against the FULL original data
python check_plan.py regionA regionB --dir peng/results

# the Region A proof that makes the gap zero
python run_baseline.py --case regionA --time 3600

# independent verification of any plan, against the FULL original data
python check_plan.py --dir results/plans regionA_grasp_s1 regionB_grasp_s1

# figures
python summarize.py && python figures.py

# rebuild this folder
python package_for_peng.py
python make_notebook.py
jupyter nbconvert --to notebook --execute --inplace share_with_peng/upper_bound_main.ipynb
```

A 10-second reproducibility check is built into the notebook and reaches
54.949206 on Region A, seed 1.

---

## What *not* to quote

Some of our Region B runs report Gurobi bounds from a **restricted** network
(a few hundred points built around a known plan): 224.0510 from the cable polish,
and 460.3627 / 400.2157 / 327.9784 / 276.1501 / 213.8731 from the Part B polish.

**These are small-model bounds and are not valid for the full problem.** A
restricted network has fewer options, so its lower bound can sit *above* the true
optimum. They are not in any `_ub` file for that reason, and they measure search
quality, nothing more. The only Region B lower bounds to quote are Peng's LB3
values in the table above.

Likewise, the full Region B model has never been built on this laptop: two
attempts hit Gurobi error 10001 (out of memory) after roughly 450 s and 337 s,
with presolve removing 0 rows and 0 columns from 4,028,654 variables, on 8 GB
with VS Code and Claude Code running (~90% memory in use at launch).
