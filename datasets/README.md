# Instance data

Every AMPL `.dat` file the project reads, in one place. These are the course's
own materials, reproduced here so the folder runs without anything outside it.
Check your course's terms before publishing this folder anywhere public.

## The two real instances

| File | Sites `P` | Substations `F` | Nodes | Edges | Quota |
|---|---|---|---|---|---|
| `regionA/regionA.dat` | 22 | 3 | 147 | 10,731 | 70 GWh |
| `regionB/regionB.dat` | 65 | 8 | 1,639 | 1,342,341 | 300 GWh |

`*_landscape.dat` adds the per-edge visual impact `h[e]` and the per-turbine
impact `s_turbine[i]` that Part B minimises. Region B's two files are ~36 MB
each; everything else here is small.

## Cost model, confirmed numerically

Both instances are exactly planar. Classical multidimensional scaling on the
cost matrix recovers coordinates with residual stress 1.8e-15 (regionA) and
4.4e-16 (regionB), so

* cable between two points costs `1.3 * straight-line km`,
* a connection to a substation costs `2.8 + 1.3 * km`,
* substation-to-substation grid links are free.

`lower_bounds/code/lb4_steiner_ratio.py` re-checks this before it runs and
refuses to produce a bound if any edge disagrees.

## The reduced instances

Everything other than `regionA/` and `regionB/` is a reduced or warm-started
instance we generated to make Region B tractable, not course material:

* `*_k10`, `*_k20` — each node keeps only its 10 or 20 cheapest edges.
* `*_term` — terminal-reduced: the sites a plan can plausibly use.
* `regionB_corr065/130/260` — corridor instances, edges within 0.65/1.30/2.60 km.
* `regionB_nn_ls_polish`, `regionB_pb_a*_s1_pbpolish` — the neighbourhood around
  a heuristic plan, handed to the exact solver to re-cable it.

`part_a/code/shrink.py`, `corridor.py` and `terminals.py` build these.
