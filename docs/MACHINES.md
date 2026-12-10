# Machines

Every timing in this project is labelled with the machine that produced it.
Timings from different machines are never compared.

## M1 — upper bounds, Part B, sensitivity, method visuals

The upper-bound side's laptop. Everything in `results/`,
`sensitivity/results/` and `method_visuals/` was produced here.

| | |
|---|---|
| CPU | 12th Gen Intel(R) Core(TM) i5-1235U (10 cores / 12 logical) |
| RAM | 7.7 GB |
| OS | Windows 11 10.0.26300 |
| Python | 3.13.7 |
| Solver | Gurobi 13.0.3, called through AMPL |

The 7.7 GB of RAM is the reason the full Region B model is never run here: it
ran out of memory (Gurobi error 10001) after about 450 s.

## M2 — lower bounds

Peng's machine. Everything in `peng/results/` was produced here, including the
LB3 bounds this project quotes as its official Region B lower bounds.

| | |
|---|---|
| CPU | **to fill** |
| RAM | **to fill** |
| OS | **to fill** |
| Python | **to fill** |
| Solver | Gurobi 14.0.0, loaded through the `amplpy` solver modules |

Known from the delivered results: the full Region B model reached 826.561598
after 3600 s with a lower bound of 0, so M2 has enough memory to build the full
model where M1 does not. LB3 at alpha = 1 took 271 s of solver time, and the
weighted LB3 sweep took 43 s to 496 s per alpha.

## Why it matters

* Region A's proven optimum (54.949206) was produced on M1, and Peng's Region A
  plan from M2 is node-for-node and edge-for-edge identical to it.
* Region B's best known plan (260.014347) is from M1; its best certified lower
  bound (228.944031) is from M2. The 11.95% gap is therefore a *team* gap
  across two machines, not a solver gap from one run.
