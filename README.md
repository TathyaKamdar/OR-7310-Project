# OR 7310 — Wind farm siting and cable routing as a quota Steiner tree

Course project for OR 7310 (Northeastern University, Fall 2026).

Two offshore regions are given as graphs of candidate turbine sites, fixed
substations and candidate cable corridors. We must choose which turbines to
build and how to cable them so that

* the selected turbines deliver at least a quota `Q` of annual energy (GWh),
* every built turbine and every substation sits in a single connected network,
* total cost (turbine build cost + cable cost) is minimised.

Unselected sites may still be used as cable junctions, so the problem is a
**quota Steiner tree** rather than a plain selection problem. Part B replaces
the objective with a blend `alpha * cost + (1 - alpha) * landscape impact`.

This folder is the **complete** project archive: every script, every result,
every figure, every run log and the instance data, in one place.

## Headline results

| Instance | Quota | Best plan found | Status | Best certified lower bound | Gap |
|---|---|---|---|---|---|
| regionA | 70 GWh | **54.949206** | proven optimal (Gurobi, 1435.5 s of a 3600 s limit, gap 0.0000%) | 54.949206 | 0.00% |
| regionB | 300 GWh | **260.014347** | heuristic (`nn_ls` + junction polish, found in ~6 s) | **248.652955** (LB4, Steiner ratio) | **4.37%** |

Gaps are `(UB - LB) / UB`.

Region B's plan uses 46 turbines and 9 junctions and delivers 301.0353 GWh.
Five hours of metaheuristics and a 600 s exact re-cabling never improved it.

**LB4 supersedes LB3 on region B.** Peng's LB3 certified 228.944031 (an 11.95%
gap). LB4 applies the Chung–Graham Steiner ratio `RHO = 0.824` to a
straight-line closure of the instance and certifies 248.652955, cutting the gap
to 4.37%. See `lower_bounds/README.md` for what LB4 does and does not replace —
the Part B alpha = 1 tables still quote LB3 on purpose, and say so.

In Part B the exact solver never beat the heuristic at any alpha in either
region, and **region A at alpha = 0.75 is now proven optimal** (objective
71.501230, gap 0.0000%, 47,971 nodes, 726.9 s). Buying landscape impact is
about seven times cheaper in region A (4.00 impact units removed per million
EUR) than in region B (0.57).

The cost-premium curve prices that trade-off directly: the first ~4% of extra
spend on region A removes **13.36%** of landscape impact; the next 5% removes
only 1.80 more. Three of its seven budget points are proven optimal, four are
not — `part_b/figures/premium_curve_regionA.png` draws the unproven ones as
ranges rather than points.

A side result, used by the figures and checked by LB4: both instances are
**exactly planar**. Classical multidimensional scaling on the cost matrix
recovers coordinates with residual stress 1.8e-15 (regionA) and 4.4e-16
(regionB), confirming the cost model `1.3 * straight-line km` per cable,
`2.8 + 1.3 * km` for a substation connection, and zero cost on grid links.

## Folder structure

```
datasets/             every AMPL .dat instance, real and reduced (see its README)

part_a/               cost-minimising quota Steiner tree (upper bounds)
  code/               benchmark.py, the exact drivers, the polishers, seed_stats.py
    models/           quota_steiner.mod, quota_steiner_v2.mod
  results/            summary tables and every plan export
    plans/            one nodes/edges pair per heuristic run
    traces/           per-second incumbent traces, used by the convergence figure
    runs/             the raw per-run output directories, exactly as written
    results_backup/   the first baseline run, kept untouched as a reference
  figures/            method comparison, convergence, cost-optimal maps

part_b/               blended objective, alpha*cost + (1-alpha)*landscape impact
  code/               partb.py, the AMPL driver, the polisher, the knapsack bounds,
                      prove_partb_alpha.py, premium_curve.py
    models/           quota_steiner_partB.mod, quota_steiner_budget.mod
  results/            alpha sweep tables, the alpha=0.75 proof, the premium curve
    plans/            one nodes/edges pair per alpha and seed
  figures/            cost/impact trade-off, alpha=0 maps, premium curve

lower_bounds/         LB1-LB3 (Peng's) and LB4 (ours)
  code/               lb4_steiner_ratio.py
  results/            Peng's bound tables and the two LB4 JSONs

sensitivity/          S1 quota sweep, S2 yield fragility, S3 visibility weight
  code/               the three analyses, the figure script, the resumable runner
  results/            tables, per-k checkpoints, plan exports
  figures/            the five sensitivity figures
  logs/               the queue's own run logs

common/               code used by more than one part, plus the supplied files
docs/                 the four written reports and the AI-use log
notebooks/            start_here.ipynb and the notebook reproducing the headlines
logs/                 every raw solver/benchmark run log, scrubbed
tools/                packaging and scheduling helpers, and sync_repo.py
handoff/              the exact package that was sent to Peng, kept as a record
```

`common/` holds `load_data.py`, `check_plan.py`, `summarize.py`, `figures.py`,
`archive.py` and the packaging scripts, plus `project_helpers.py` and
`run_model.py` **exactly as supplied** with the course materials.

### Running the code from here

The code was written to run from a single flat directory containing both the
scripts and `datasets/`. This archive groups the scripts by part instead, so to
re-run anything, copy the scripts you need next to `datasets/` first:

```bash
mkdir work && cp -r datasets work/
cp common/*.py part_a/code/*.py part_b/code/*.py work/
cp part_a/code/models/*.mod part_b/code/models/*.mod work/
cd work && python benchmark.py --region regionA --method grasp --seconds 60 --seed 1
```

`lower_bounds/code/lb4_steiner_ratio.py` additionally imports `read_instance`
and `lb3_bound` from Peng's `lower_bounds.py`, which sits beside it on disk but
is **not committed** — it is his work, not ours to publish. See `.gitignore`.

## Data

Unlike the earlier `OR7310_project_repo`, the instance files **are** included
here, under `datasets/`. They are the course's own materials; check your
course's terms before publishing this folder anywhere public. The two region B
files are ~36 MB each. The originals are also on Zenodo, DOI
**10.5281/zenodo.10600575**.

AMPL and Gurobi licences are required for the exact runs and are **not**
included. Nothing here embeds a licence file, a licence identifier or a
credential, and no absolute local path or e-mail address survives the scrub.

## Reproducing

The supplied `requirements.txt` lists only `amplpy` and `pandas`; it is left
exactly as the course shipped it. The code also imports **numpy**,
**matplotlib** and **scipy**, so install all five:

```bash
python -m pip install -r requirements.txt numpy matplotlib scipy
```

An AMPL + Gurobi installation is needed for the exact runs. The heuristics,
`check_plan.py`, `seed_stats.py` and every figure need no solver.

### Heuristic upper bounds

```bash
python benchmark.py --suite overnight                       # the full suite
python benchmark.py --region regionA --method grasp --seconds 60 --seed 1
python benchmark.py --region regionB --method nn_ls --seconds 60 --seed 1
python seed_stats.py                                        # seed spread + convergence figure
```

Seeded methods (`grasp`, `sa`, `tabu`, `memetic`) were run with seeds 1-5 at a
60 s budget per seed for region A and 300 s for region B. The region B best
plan comes from the deterministic `nn_ls` construction, so it needs no seed.
GRASP and memetic reach the best known plan on 5 seeds out of 5 in both
regions; tabu reaches it on 1 of 5.

### Exact runs

```bash
python run_baseline.py --case regionA --time 3600     # proves 54.949206
python cable_polish.py --tag regionA_grasp_s1 --time 600
```

`run_baseline.py` refuses `regionB`: the full region B model exhausts memory on
M1 (Gurobi error 10001 after ~450 s). Region B exact work is therefore
restricted to small neighbourhoods of a plan, and **any bound those runs report
is a small-model bound, valid only for the restricted network — never for the
full region B problem.**

### Part B

```bash
python partb.py --region regionA --seconds 60 --seeds 1,2,3
python run_partb_ampl.py --case regionA --alphas 0,0.25,0.5,0.75,1 --time 300
python partb_polish.py --tag regionB_pb_a05_s1 --alpha 0.5 --time 300
python partb_lower_bounds.py regionA

python prove_partb_alpha.py --case regionA --alpha 0.75 --time 2700   # proves 71.501230
python premium_curve.py                                               # the 7-budget sweep
python premium_curve.py --rebuild                                     # table+figure, no solver
```

### Lower bounds

```bash
python lb4_steiner_ratio.py datasets --time-limit 2400
```

LB4 first verifies that every cable cost is an exact straight-line distance and
stops if any is not. Region A returns 52.071316 (valid but slack — region A is
already proven optimal); region B returns 248.652955 in 333.0 s.

### Sensitivity analysis

```bash
cd sensitivity/code
powershell -ExecutionPolicy Bypass -File run_sensitivity_queue.ps1   # ~3 h on M1
python sensitivity_summary.py                                        # the S1/S2/S3 tables
```

The queue skips any job already marked OK in `results/run_status.csv` and
resumes an interrupted S3 scan at the next weight `k`, so it is safe to run
repeatedly. `pause_sensitivity.ps1` stops it.

### Checking and summarising

```bash
python check_plan.py regionA_grasp_s1_polished regionB_nn_ls_polished
python summarize.py          # writes summary_benchmark.csv, summary_partb.csv
python figures.py            # writes the figures
```

`check_plan.py` is deliberately independent: it uses neither AMPL nor
`project_helpers.py`, and re-verifies every plan against the untouched instance
file. Every plan in this archive passes it on the full original data.

## Machines

| Label | Description |
|---|---|
| **M1** | The laptop every result here was produced on: 12th Gen Intel Core i5-1235U (10 cores / 12 logical), 7.7 GB RAM, Windows 11 (10.0.26300), Python 3.13.7, Gurobi 13.0.3 via amplpy. Every result row carries `machine = M1`. |
| **M2** | A teammate's machine, used only for cross-checks. Its exact specification was not recorded on our side. It solved the region A baseline to 54.949206 in 395 s, and ran the region B baseline for the full 3600 s limit without closing the gap (objective 826.561598, bound 0). |

Timings are not comparable between M1 and M2 and are never mixed in a table.

## Team

| Role | Who |
|---|---|
| Upper bounds (heuristics, exact region A, polishing), Part B, sensitivity, LB4 | archive author |
| Lower bounds LB1-LB3, including the region B bound 228.944031 at kappa = 33/65 | Peng |
| Project teammate | Darshit |

Peng's **results** are included, with his agreement, under
`lower_bounds/results/`. His **source** is not: `lower_bounds.py` is kept on
disk so LB4 runs, but `.gitignore` holds it back, and his notebook and logs are
not here at all.

## Where to find what

| You want | Look in |
|---|---|
| the best cost-only plans and how they were found | `part_a/` |
| the cost/impact trade-off and the premium curve | `part_b/` |
| how good the region B plan provably is | `lower_bounds/` |
| what happens when the quota or the yield moves | `sensitivity/` |
| the written reports | `docs/` |
| what a given run actually printed | `logs/`, `part_a/results/runs/` |
| how AI was used, run by run | `docs/LLM_use_log.md` |
