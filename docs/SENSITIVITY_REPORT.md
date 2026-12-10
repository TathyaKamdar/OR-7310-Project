# Sensitivity analysis — quota, yield risk and visibility weighting

OR 7310 project, upper-bound and Part B side. Run 2026-12-07 on machine **M1**.

Three questions:

* **S1** — what does a higher energy quota cost, and what does a safety buffer
  on top of the quota cost?
* **S2** — if the turbines yield less than forecast, which plans still meet the
  original quota, and by how much do the others miss?
* **S3** — if turbine visibility is weighted more heavily than cable
  visibility, which turbines does the plan give up, and at what cost?

## How to read these numbers

Every plan here is **heuristic**: GRASP plus the junction polish, at the time
budgets given below. None of them is proved optimal, and no claim of optimality
is made. The one exception is the Region A base plan at `m = 1.00`, whose cost
54.949206 was proved optimal by Gurobi in earlier work; the sweep reproduces it
but does not re-prove it.

Lower bounds in the S1 tables are the **knapsack bound**: an exact dynamic
program over each turbine's build cost plus its cheapest incident cable, with
energies rounded up. Rounding up can only weaken the bound, so it stays valid.
It ignores connectivity entirely, which is why the gaps are large (22–30%);
they measure the bound's weakness as much as the plan's.

All timings are wall clock on M1 and depend on background load.

**Machine M1** — 12th Gen Intel Core i5-1235U (10 cores / 12 logical), 7.7 GB
RAM, Windows 11 (10.0.26300), Python 3.13.7. Every result row carries
`machine = M1`.

### Verification

Every plan in every table passed two independent checks:

1. the scenario check — the plan is a tree spanning its own points, reaches the
   root, contains every substation, and meets the quota it was solved for;
2. the full-data check — the plan re-scored against the untouched instance
   file, confirming every cable exists at the same cost and the recomputed
   total matches the reported one.

**55 plans, 0 failures.** Both columns read `PASS` in every row of
`s1_quota_regionA.csv`, `s1_quota_regionB.csv`, `s3_visibility_regionA.csv`
and `s3_visibility_regionB.csv`.

### Sanity checks demanded by the brief

| Check | Expected | Got | |
|---|---|---|---|
| S1 region A at `m = 1.00` | 54.949206 | 54.949206 | MATCH |
| S1 region B at `m = 1.00` | 260.014347 | 260.014347 | MATCH |
| S3 region A at `k = 1` | C 57.137887, L 114.591261 | C 57.137887, L 114.591261 | MATCH |

The script also prints a `SANITY k=1` line at the end of the **Region B** S3
run, comparing against the same Region A reference constants. That comparison
is meaningless — there is no published reference plan for Region B — and it
should be ignored. It is a cosmetic flaw in the print statement, not a failed
check.

### Seeds and budgets

| Analysis | Seeds | Budget per run | Runs |
|---|---|---|---|
| S1 region A | 1, 2, 3 | 60 s GRASP + junction polish | 27 |
| S1 region B | 1, plus `nn_ls` once per level | 120 s GRASP + junction polish | 18 |
| S2 | none (no optimisation; plans re-scored) | — | 60 rows |
| S2 Monte Carlo | fixed seed 20261207 | 10,000 samples | 20 rows |
| S3 region A | 1 | 20 s per (k, alpha) | 55 |
| S3 region B | 1 | 60 s per (k, alpha) | 30 |

On Region A all three seeds returned the **same cost at all nine quota
levels** — the instance is small enough that 60 s of GRASP is saturating.

---

## S1 — the cost of the quota, and of a safety buffer

The quota is scaled by a multiplier `m`: Region A uses `Q = 70m`, Region B uses
`Q = 300m`. The buffer levels have a direct reading: designing for `Q/(1-d)`
absorbs a shortfall of `d`, so `m = 1.01, 1.03, 1.05, 1.10` corresponds to
designing for yields about **1%, 3%, 5% and 9%** below forecast.

![S1](../sensitivity/figures/s1_cost_vs_quota.png)

### Region A (base quota 70 GWh, base cost 54.949206)

| m | Q, GWh | cost | turbines | junctions | energy | margin | knapsack LB | gap | Jaccard vs base | extra cost per extra GWh |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.85 | 59.5 | 46.004978 | 8 | 0 | 60.790 | +2.17% | 34.476586 | 25.06% | 0.545 | — |
| 0.90 | 63.0 | 50.164481 | 8 | 2 | 63.038 | +0.06% | 35.106290 | 30.02% | 0.545 | 1.850 |
| 0.95 | 66.5 | 51.741971 | 9 | 0 | 66.669 | +0.25% | 39.239655 | 24.16% | 0.500 | 0.435 |
| **1.00** | **70.0** | **54.949206** | 9 | 2 | 70.086 | +0.12% | 39.815566 | 27.54% | 1.000 | 0.938 |
| 1.01 | 70.7 | 56.263323 | 9 | 2 | 70.873 | +0.24% | 40.169460 | 28.60% | 0.800 | 1.670 |
| 1.03 | 72.1 | 57.169940 | 10 | 1 | 72.424 | +0.45% | 44.007002 | 23.02% | 0.462 | 0.585 |
| 1.05 | 73.5 | 57.669579 | 10 | 1 | 73.909 | +0.56% | 44.097607 | 23.53% | 0.583 | 0.336 |
| 1.10 | 77.0 | 60.064775 | 10 | 2 | 77.222 | +0.29% | 44.697946 | 25.58% | 0.727 | 0.723 |
| 1.20 | 84.0 | 64.439405 | 11 | 3 | 84.029 | +0.04% | 49.641804 | 22.96% | 0.818 | 0.643 |

### Region B (base quota 300 GWh, base cost 260.014347)

| m | Q, GWh | cost | turbines | junctions | energy | margin | knapsack LB | gap | Jaccard vs base | extra cost per extra GWh |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.85 | 255.0 | 215.324475 | 38 | 8 | 256.217 | +0.48% | 168.154078 | 21.91% | 0.826 | — |
| 0.90 | 270.0 | 231.798504 | 41 | 8 | 270.024 | +0.01% | 177.737029 | 23.32% | 0.891 | 1.193 |
| 0.95 | 285.0 | 244.703248 | 43 | 6 | 285.535 | +0.19% | 191.143286 | 21.89% | 0.935 | 0.832 |
| **1.00** | **300.0** | **260.014347** | 46 | 9 | 301.035 | +0.35% | 200.820430 | 22.77% | 1.000 | 0.988 |
| 1.01 | 303.0 | 262.951636 | 46 | 11 | 303.316 | +0.10% | 205.020998 | 22.03% | 0.957 | 1.288 |
| 1.03 | 309.0 | 269.547269 | 47 | 11 | 309.052 | +0.02% | 209.652731 | 22.22% | 0.898 | 1.150 |
| 1.05 | 315.0 | 276.237276 | 48 | 11 | 315.219 | +0.07% | 214.267225 | 22.43% | 0.918 | 1.085 |
| 1.10 | 330.0 | 292.391407 | 51 | 10 | 330.253 | +0.08% | 227.852530 | 22.07% | 0.902 | 1.075 |
| 1.20 | 360.0 | 323.621305 | 56 | 12 | 360.507 | +0.14% | 251.494809 | 22.29% | 0.821 | 1.032 |

### What the buffer costs

| buffer | designs for | Region A premium | Region B premium |
|---|---|---|---|
| m = 1.01 | 1% shortfall | +2.39% | +1.13% |
| m = 1.03 | 3% | +4.04% | +3.67% |
| m = 1.05 | 5% | +4.95% | +6.24% |
| m = 1.10 | 9% | +9.31% | +12.45% |

### Reading S1

**The cost curve is a staircase, not a line.** Cost is flat across a range of
quotas and then jumps when one more turbine must be built. Region A jumps at
8 → 9 → 10 → 11 turbines; Region B climbs 38 → 56. Every plan lands just above
its quota — margins are 0.01% to 2.17%, usually under 0.5% — so there is no
free headroom anywhere on the curve.

**Region A's step structure makes the marginal cost erratic.** Extra cost per
extra GWh swings between 0.336 and 1.850 depending on whether the next quota
step forces a new turbine or merely a re-cabling. Region B, with 65 candidate
sites, is far smoother: 0.83 to 1.29, mostly near 1.0.

**Buffers are cheaper in Region A at small sizes and dearer at large ones.**
Up to 3% Region A pays about the same premium as the shortfall it insures
against; Region B pays less than the shortfall. At 9%, Region B pays 12.45%
for 9% of protection, the worst ratio in the table.

**Plans are not stable under the quota.** Jaccard overlap with the base plan
falls as low as 0.462 in Region A: a 3% quota increase replaces more than half
the turbine set. Region B is far steadier, never below 0.821, because 46 of 65
sites are already in the base plan and the marginal choices are at the edges.

**The knapsack gaps say more about the bound than the plans.** They sit at
22–30% throughout and do not shrink with quota. The bound ignores connectivity,
and on these instances cabling is 23% of Region B's cost, so a bound that
prices only the cheapest incident cable per turbine cannot close.

### A note on method, Region B

Each Region B level was solved twice: 120 s of GRASP, and the deterministic
`nn_ls` construction. The table reports the cheaper of the two. GRASP won at
eight of the nine levels; at `m = 1.00` the two agreed to all six decimals on
260.014347. So taking the minimum changed no published number here — but it is
the correct rule, and without it the `m = 1.00` sanity check would have been
decided by whichever method happened to be favoured.

---

## S2 — how fragile the plans are to a yield shortfall

No optimisation. Existing plans are re-scored with every turbine's energy
multiplied by `(1 - d)`, and tested against the **original** quota (70 and 300
GWh), not the inflated quota they were built for.

![S2](../sensitivity/figures/s2_fragility.png)

### Breakeven: the drop at which each plan first misses the original quota

| plan | Region A turbines | Region A energy | Region A breakeven | Region B turbines | Region B energy | Region B breakeven |
|---|---|---|---|---|---|---|
| base | 9 | 70.086 | **0.12%** | 46 | 301.035 | **0.34%** |
| buffer m = 1.01 | 9 | 70.873 | 1.23% | 46 | 303.316 | 1.09% |
| buffer m = 1.03 | 10 | 72.424 | 3.35% | 47 | 309.052 | 2.93% |
| buffer m = 1.05 | 10 | 73.909 | 5.29% | 48 | 315.219 | 4.83% |
| buffer m = 1.10 | 10 | 77.222 | 9.35% | 51 | 330.253 | 9.16% |

### Survival at the tested drops

| plan | 0.5% | 1% | 2% | 3% | 5% | 10% |
|---|---|---|---|---|---|---|
| Region A base | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Region A m = 1.01 | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Region A m = 1.03 | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ |
| Region A m = 1.05 | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ |
| Region A m = 1.10 | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ |
| Region B base | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Region B m = 1.01 | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Region B m = 1.03 | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Region B m = 1.05 | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ |
| Region B m = 1.10 | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ |

### Optional: random yields

Each turbine's energy is multiplied by an **independent** `Normal(1, sigma)`
factor. 10,000 samples, fixed seed 20261207. The distribution is not truncated,
so a factor can exceed 1 or fall below 0.

**State the assumption clearly: independence across turbines is an assumption,
not a property of the data.** Turbines in one wind farm share a wind regime. A
bad wind year moves them together, which is a single common factor rather than
46 independent ones. Correlated yields would give a much wider spread on the
total and therefore lower probabilities than the table below. These numbers are
an optimistic bound on reliability, and the same caveat is stored in
`results/s2_random_yield_assumption.json`.

| plan | Region A P(meet), sigma 3% | sigma 5% | Region B P(meet), sigma 3% | sigma 5% |
|---|---|---|---|---|
| base | 0.558 | 0.526 | 0.781 | 0.680 |
| buffer m = 1.01 | 0.894 | 0.768 | 0.993 | 0.928 |
| buffer m = 1.03 | 0.9998 | 0.982 | 1.000 | 1.000 |
| buffer m = 1.05 | 1.000 | 0.9998 | 1.000 | 1.000 |
| buffer m = 1.10 | 1.000 | 1.000 | 1.000 | 1.000 |

![S2 random yields](../sensitivity/figures/s2_random_yield.png)

### Reading S2

**Both base plans are on a knife edge.** Region A clears its quota by 0.086 GWh
and Region B by 1.035 GWh. Any shortfall at all — 0.12% and 0.34% respectively
— and the plan misses. This is not a defect in the plans; it is what
cost-minimisation under a hard quota produces. The optimiser has no reason to
buy margin it is not asked for.

**The `Q/(1-d)` reading of the buffer is accurate.** A buffer sized for a `d`
shortfall breaks even within about half a percentage point of `d` in every
case. The rule is reliable enough to size a buffer directly from a target
shortfall.

**Under random yields, the base plans are close to a coin flip.** 0.558 and
0.526 in Region A. The reason Region B does better at the same sigma (0.781,
0.680) is pooling: 46 independent factors average out more than 9 do. That
advantage is exactly what disappears if yields are correlated — which is the
realistic case, and the reason not to lean on these probabilities.

**A 3% buffer buys most of the available protection.** Region A goes from 0.558
to 0.9998 at sigma 3%, Region B from 0.781 to 1.000, for a cost premium of
4.04% and 3.67%. Going from 3% to 10% roughly doubles the premium and adds
almost nothing to the probability.

---

## S3 — weighting turbine visibility more heavily

The impact of a plan is `L_k = sum h*x + k * sum s_turbine*z`: cable visibility
plus `k` times turbine visibility. `k = 1` is the Part B objective. For each `k`
the Part B heuristic is run across a scan of the blend parameter alpha, any plan
whose cost exceeds the budget is discarded, and the lowest `L_k` among the
survivors is kept.

* Region A budget: `C <= 57.147174` (= 54.949206 × 1.04), alpha in 0, 0.1, …, 1
* Region B budget: `C <= 270.414921` (= 260.014347 × 1.04), alpha in 0, 0.2, …, 1

`L_k` is the objective being minimised and is **not comparable across `k`** —
it is scaled by `k` by construction. The comparable column is `L true`, the
impact at `k = 1`.

The budget binds hard: of 55 (k, alpha) combinations on Region A, **36 were
over budget and discarded**; on Region B, 9 of 30.

### Region A

![S3 region A](../sensitivity/figures/s3_stability_regionA.png)

| k | alpha chosen | cost C | L_k | true L | turbines | junctions | avg site scenicness | cable km | Jaccard vs k=1 |
|---|---|---|---|---|---|---|---|---|---|
| 0.5 | 0.6 | 57.137887 | 82.591261 | 114.591261 | 10 | 0 | 6.400 | 8.249 | 1.000 |
| **1** | 0.6 | 57.137887 | 114.591261 | 114.591261 | 10 | 0 | 6.400 | 8.249 | 1.000 |
| 2 | 0.9 | 55.348949 | 185.988609 | 126.988609 | 9 | 0 | 6.556 | 10.248 | 0.357 |
| 3 | 0.8 | 55.348949 | 244.988609 | 126.988609 | 9 | 0 | 6.556 | 10.248 | 0.357 |
| 5 | 0.6 | 55.408980 | 362.889988 | 126.889988 | 9 | 0 | 6.556 | 10.294 | 0.357 |

Turbine sets:

* `k = 0.5` and `k = 1`: 123 125 126 127 130 131 133 135 137 138
* `k = 2`, `3`, `5`: 123 125 126 127 129 130 136 139 143

### Region B

![S3 region B](../sensitivity/figures/s3_stability_regionB.png)

| k | alpha chosen | cost C | L_k | true L | turbines | junctions | avg site scenicness | cable km | Jaccard vs k=1 |
|---|---|---|---|---|---|---|---|---|---|
| 0.5 | 0.4 | 263.046794 | 514.367284 | 692.867284 | 46 | 6 | 7.761 | 44.790 | 0.957 |
| **1** | 0.4 | 263.256476 | 692.300860 | 692.300860 | 46 | 6 | 7.739 | 44.938 | 1.000 |
| 2 | 0.2 | 265.379605 | 1043.999470 | 692.999470 | 46 | 9 | 7.630 | 46.582 | 0.878 |
| 3 | 0.2 | 270.157777 | 1394.316320 | 694.316320 | 46 | 9 | 7.609 | 48.160 | 0.769 |
| 5 | 0.8 | 263.862260 | 2088.494029 | 700.494029 | 45 | 11 | 7.711 | 48.759 | 0.750 |

### Reading S3

**Region A has a sharp regime change between k = 1 and k = 2.** Below it, the
plan is the 10-turbine knee plan. At and above it, the plan switches to a
9-turbine set and then does not move again through `k = 5`: identical turbines
at `k = 2`, `3` and `5`. Jaccard overlap with the `k = 1` plan collapses to
**0.357** — only 5 of 14 turbines are common to both regimes — and then stays
flat. The sensitivity is concentrated entirely in one threshold.

**Dropping a turbine costs cable.** The 9-turbine plans are *cheaper*
(55.348949 against 57.137887) but have *higher* true impact (126.99 against
114.59) and need 2.0 km more cable. Removing a turbine means routing further to
reach the remaining ones, and the cable visibility that buys back exceeds the
turbine visibility saved. Weighting turbine visibility more heavily therefore
makes the plan worse on the true `k = 1` measure — which is the point of the
exercise: it shows what the weight is actually buying.

**Average site scenicness barely moves** — 6.400 to 6.556 in Region A, 7.761 to
7.609 in Region B. The heuristic is not finding meaningfully less visible
turbines; it is trading turbine count against cable length.

**Region B is far more stable.** The turbine count holds at 46 until `k = 5`,
where it drops to 45, and Jaccard stays at or above 0.750. What moves instead
is the cabling: junctions rise 6 → 11 and cable length 44.8 → 48.8 km as `k`
increases. With 65 candidate sites the plan has room to re-route rather than
re-select.

**The budget, not `k`, is the binding constraint on Region A.** Two thirds of
the Region A scan was discarded for exceeding 57.147174. The plans that survive
are those that happen to be cheap, which is why the chosen alpha jumps around
(0.6, 0.6, 0.9, 0.8, 0.6) rather than falling monotonically as `k` rises.

---

## Outputs

### Tables (`results/`)

| File | Rows | Contents |
|---|---|---|
| `s1_quota_regionA.csv` | 27 | every Region A run, all seeds |
| `s1_quota_regionB.csv` | 18 | every Region B run, GRASP and `nn_ls` |
| `s2_fragility.csv` | 60 | 10 plans × 6 yield drops |
| `s2_random_yield.csv` | 20 | 10 plans × 2 sigmas |
| `s2_random_yield_assumption.json` | — | the Monte Carlo model and its caveat |
| `s3_visibility_regionA.csv` | 5 | chosen plan per `k` |
| `s3_visibility_regionB.csv` | 5 | chosen plan per `k` |
| `s3_alpha_scan_regionA.csv` | 55 | every (k, alpha), in or over budget |
| `s3_alpha_scan_regionB.csv` | 30 | every (k, alpha), in or over budget |
| `s3_*_k*.csv` | — | per-`k` checkpoints, written as each `k` finishes |
| `run_status.csv` | 8 | every job, outcome and wall-clock window |

`results/plans/` holds a nodes and edges CSV for each selected plan.

### Figures (`figures/`)

| File | Shows |
|---|---|
| `s1_cost_vs_quota.png` | cost against quota for both regions, turbine counts marked, 100–110% buffer zone shaded, knapsack bound drawn |
| `s2_fragility.png` | spare energy against yield drop, per plan, with the quota line |
| `s2_random_yield.png` | probability of meeting the quota under random yields |
| `s3_stability_regionA.png` | turbine × `k` stability grid plus summary panel |
| `s3_stability_regionB.png` | the same for Region B |

The S3 grids draw only the turbines that **change** across `k`; those built in
every plan are counted in the subtitle. Region B would otherwise be 55 rows of
which 35 are constant.

### Run record

| Job | Window | Outcome |
|---|---|---|
| `s2_base` | 14:00:02 → 14:00:19 | OK |
| `s1_regionA` | 14:00:19 → 14:27:36 | OK |
| `s1_regionB` | 14:39:25 → 15:08:05 | OK |
| `s3_regionA` | 15:08:05 → 15:26:53 | OK |
| `s2_full` | 15:26:54 → 15:27:09 | OK |
| `s2_base` (stray re-run, see below) | 18:14:18 → 18:14:34 | OK |
| `s3_regionB` | 18:16:39 → 19:17:02 | OK |
| `figures` | 19:17:02 → 19:17:11 | OK |

The run was paused at 15:46 and resumed at 18:14. Two interruptions are worth
recording honestly:

* `s1_regionB` was stopped at 14:39 and restarted after a defect was fixed in
  `s1_quota.py` — it had been selecting the best GRASP run rather than the best
  run over all methods.
* The first resume attempt re-ran `s2_base` because the queue's "already done"
  test mis-parsed `run_status.csv` (unquoted commas in the description column
  shifted every field). That stray run overwrote `s2_fragility.csv` with
  base-plan rows only; it was restored by re-running `s2_fragility.py --full
  --mc`, which reproduced all 60 fragility and 20 Monte Carlo rows. The
  duplicate status row is left in place rather than deleted.

Both are described in full in `../LLM_use_log.md`.

### Reproducing

From `sensitivity/scripts/`:

```bash
powershell -ExecutionPolicy Bypass -File run_sensitivity_queue.ps1
```

The queue skips any job already marked OK and resumes an interrupted S3 scan at
the next `k`. `pause_sensitivity.ps1` stops it. Individual analyses:

```bash
python s1_quota.py --region regionA --seeds 1,2,3 --seconds 60
python s1_quota.py --region regionB --seeds 1 --seconds 120 --nnls
python s2_fragility.py --full --mc
python s3_visibility.py --region regionA --budget 57.147174 --seconds 20
python s3_visibility.py --region regionB --budget 270.414921 --seconds 60 \
       --alphas 0,0.2,0.4,0.6,0.8,1
python figures_sens.py
```

Nothing under `sensitivity/` writes to any existing results folder, and
`quota_steiner.mod`, `project_helpers.py`, `run_model.py` and the datasets were
not modified. The full Region B AMPL model was not run.
