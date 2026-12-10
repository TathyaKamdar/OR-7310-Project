# Lower bounds

This side of the project is **Peng's** work: LB1, LB2 and the certified LB3,
all computed on machine M2 (see docs/MACHINES.md).

His result files are committed here, in `results/`, with his agreement. They
are the source of every lower bound quoted below:

| File | What it holds |
|---|---|
| `results/regionA_lower_bounds.json`, `results/regionB_lower_bounds.json` | LB1, LB2 and both LB3 variants per instance, each with the turbine set it selected |
| `results/regionA_lower_bounds.csv`, `results/regionB_lower_bounds.csv` | the same bounds as a flat table |
| `results/regionB_weighted_lower_bounds.json`, `results/regionB_weighted_lower_bounds.csv` | the per-alpha weighted run behind the Part B bounds |
| `results/regionB_weighted_lower_bounds_summary.csv` | the summary that this repository's Part B table and figure read |

Two things of his are deliberately **not** here. His notebook (`main.ipynb`) and
his solver code (`lower_bounds.py`) are his to publish, and were not asked for.
No solver log travels at all, from either side: a Gurobi log names the licence
and its licensee.

## Part A: the headline bounds

| Instance | Best certified lower bound | Source |
|---|---|---|
| regionA | 54.949206 | Gurobi optimality proof on the full model (ours, M1) |
| regionB | 248.652955 | LB4, the Steiner-ratio bound (ours, M1) |

Region B therefore carries a **4.37%** gap against our best plan of 260.014347,
down from the 11.95% that Peng's LB3 left.

### LB4, and what it does and does not replace

`code/lb4_steiner_ratio.py`, output in `results/regionA_lb4.json` and
`results/regionB_lb4.json`, computed on M1. The cable costs are exact
straight-line distances - the script rebuilds planar coordinates from the cost
matrix and re-derives every cable, agreeing to 8.5e-14 M EUR - so any connecting
network, junctions included, is at least 0.824 times the minimum spanning tree of
the points it joins (Chung and Graham, 1985). Minimising that over quota-feasible
turbine sets, plus the one substation charge every plan pays, bounds the whole
problem from below. It is solved with Peng's LB3 MILP, with straight-line
distances in place of shortest-path costs.

| Region | LB4 | Peng's best LB3 | Best plan | Gap on LB4 |
|---|---|---|---|---|
| regionA | 52.071316 | 46.667003 | 54.949206 | 5.24%, and slack: Region A is already proven optimal |
| regionB | 248.652955 | 228.944031 | 260.014347 | 4.37% |

LB4 prices **cost only**. It is therefore the better bound for Part A and for the
Part B column at alpha = 1, where the objective is the cost, and it says nothing
at all about any alpha below 1 - there Peng's weighted LB3 remains the only
bound we have. Note that `part_b/results/partb_bounds_official.csv` and
`part_b/figures/fig8_partb_bounds.png` still quote LB3's 228.944031 in the
alpha = 1 row: they have deliberately not been regenerated, because propagating
LB4 into the Part B tables was not part of the work that produced it.

## Part B: the official lower bounds, one per alpha

Region B's Part B bounds are Peng's **weighted LB3 (beta = 66/130)**, which is
the same coefficient as kappa = 33/65. These replace the blended knapsack as
the official bound at every alpha.

| alpha | our best plan | LB3 (beta = 66/130) | gap | our knapsack (cross-check) |
|---|---|---|---|---|
| 0 | 690.286460 | 524.787371 | 23.98% | 398.352700 |
| 0.25 | 585.039489 | 451.638080 | 22.80% | 350.057300 |
| 0.5 | 477.768588 | 378.488429 | 20.78% | 300.649700 |
| 0.75 | 369.885645 | 305.259784 | 17.47% | 250.790100 |
| 1 | 260.014347 | 228.944031 | 11.95% | 200.820400 |

Our own blended knapsack (`part_b/code/partb_lower_bounds.py`) is kept as an
independent cross-check, not as the bound: all five of its Region B values
reproduce Peng's **LB2** column exactly, which is the reason to trust his much
stronger LB3. The full table is
`part_b/results/partb_bounds_official.csv` and the figure is
`part_b/figures/fig8_partb_bounds.png`.

Region A's Part B bounds remain ours, from AMPL on the full graph (M1). **Four**
of the five alphas are now proven: alpha = 0.75 was closed on M1 with
`part_b/code/prove_partb_alpha.py`, reaching a 0.0000% gap at objective
71.501230 after 47,971 nodes and 727 s, which confirmed the plan already held
rather than improving on it.

## His plans, re-checked here

Both of Peng's exported plans were re-scored against the full original data
with our `check_plan.py`:

| Instance | Cost | Verdict |
|---|---|---|
| regionA | 54.949206 | PASS, and node-for-node and edge-for-edge identical to our optimal plan |
| regionB | 826.561598 | PASS, valid but far above our 260.014347, so it changes no upper bound |

Note on naming: kappa is called `alpha` in Peng's `lower_bounds.py`, and beta in
his weighted summary. It is renamed here so it cannot be confused with the
Part B blend parameter alpha.
