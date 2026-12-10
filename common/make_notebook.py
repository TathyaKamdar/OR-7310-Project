"""Build share_with_peng/upper_bound_main.ipynb, laid out like Peng's main.ipynb.

Usage:
    python make_notebook.py
    jupyter nbconvert --to notebook --execute --inplace share_with_peng/upper_bound_main.ipynb

Writes only share_with_peng/; nothing in results/ is modified.
"""
import nbformat as nbf
from pathlib import Path

BASE = Path(__file__).resolve().parent
OUT = BASE / "share_with_peng" / "upper_bound_main.ipynb"

nb = nbf.v4.new_notebook()
C = []
md = lambda s: C.append(nbf.v4.new_markdown_cell(s.strip()))
co = lambda s: C.append(nbf.v4.new_code_cell(s.strip()))

# ------------------------------------------------------------------ title
md(r"""
# Upper bounds and Part B — OR 7310

Our half of the project: finding **cheap feasible plans** (upper bounds) and the
Part B cost/landscape trade-off. Peng's half is the lower bounds.

**File naming.** Everything produced by us carries the suffix `_ub`. Peng's file
names are never touched, so the two sets can be dropped into one folder.

> **Note on the letter α.** Peng's `lower_bounds.py` uses `alpha` for the MST
> coefficient in his bound. In this notebook that quantity is always called
> **κ (kappa)**, so it can never be confused with the **Part B α**, which is the
> weight between cost and landscape impact in `α·cost + (1−α)·impact`.
> His LB3 uses **κ = 33/65**, written **β = 66/130** in his weighted summary
> (the same value).
""")

# ------------------------------------------------------------------ setup
md("""
## Setup

`datasets/` is deliberately **not** shipped inside `share_with_peng/`, so the one
cell that reruns GRASP needs a project checkout that has it. Everything else
reads only the saved result files in `results/`.
""")

co(r"""
import json, sys
from pathlib import Path

import pandas as pd
from IPython.display import Image, display

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 50)

NB = Path.cwd()
if not (NB / "results").is_dir():          # executed from somewhere else
    NB = next(p for p in [NB] + list(NB.parents) if (p / "results").is_dir())
RESULTS, CODE = NB / "results", NB / "code"

# benchmark.py resolves datasets/ relative to its own location, so prefer a
# project checkout that actually has the data; fall back to our shipped copies.
PROJECT = next((p for p in (NB.parent, NB, NB.parent.parent)
                if (p / "datasets").is_dir()), None)
sys.path.insert(0, str(CODE))
if PROJECT is not None:
    sys.path.insert(0, str(PROJECT))

import load_data, benchmark

print("notebook folder :", NB)
print("results         :", RESULTS)
print("datasets found  :", PROJECT if PROJECT else "NOT FOUND (reproducibility cell will be skipped)")
""")

# ------------------------------------------------------- Part A upper bounds
md(r"""
## Upper bounds (Part A)

### How the plans are built

The quota Steiner problem asks us to pick turbines meeting an energy quota and
join every built turbine and every substation into one tree, minimising cable
cost plus build cost. We attack it in three stages:

1. **GRASP chooses *which* turbines to build.** This is the hard part — it is a
   knapsack-like choice, and it dominates the cost (on Region B, turbine build
   cost is 76.6% of the total).

2. **With the turbine set fixed, the cheapest cabling is exact, not heuristic.**
   Cable cost is a straight-line distance, so on the terminals-only network the
   optimal cabling of a fixed set of points is precisely the **minimum spanning
   tree** of those points. No search is needed for this step — the MST *is* the
   optimum for that set.

3. **Junction polish.** A junction can only pay at a genuine 3-way (Y) split,
   because a detour `u → j → v` is never shorter than `u → v`. The polish tries
   a small set of candidate junctions and keeps any that reduce the MST. It is
   worth 0.32% on Region A and 0.63% on Region B — real, but small.

Every resulting plan is then checked by `check_plan.py`, which uses **neither
AMPL nor `project_helpers.py`**: it re-reads the exported CSVs, looks each cable
up in the untouched original data file, and recomputes the cost from scratch.
That recomputed cost is what we report.
""")

co(r"""
summaries = {}
for region in ("regionA", "regionB"):
    summaries[region] = json.loads((RESULTS / f"{region}_ub_summary.json").read_text())

keys = ["status", "objective_million_EUR", "best_bound", "relative_gap",
        "energy_GWh", "quota_GWh", "selected_vertices", "selected_edges",
        "selected_turbines", "is_tree", "all_fixed_selected",
        "independently_validated", "solve_seconds", "model_load_seconds",
        "time_limit", "threads", "solver_options",
        "method", "seed", "budget_seconds", "junctions_used"]

pd.DataFrame({r: {k: s.get(k) for k in keys} for r, s in summaries.items()})
""")

co(r"""
print("bound provenance\n")
for region, s in summaries.items():
    print(f"{region}: best_bound = {s['best_bound']}")
    print(f"   {s['bound_source']}\n")
print("machine:", json.dumps(summaries["regionA"]["machine"], indent=2))
""")

md("""
### The plans themselves

Peng's column names exactly: `u, v, cost_million_EUR` for edges and
`node_id, cost_million_EUR` for nodes.
""")

co(r"""
for region in ("regionA", "regionB"):
    e = pd.read_csv(RESULTS / f"{region}_ub_edges.csv")
    n = pd.read_csv(RESULTS / f"{region}_ub_nodes.csv")
    print(f"{region}: {len(n)} nodes, {len(e)} cables, "
          f"cable cost {e.cost_million_EUR.sum():.6f}, "
          f"build cost {n.cost_million_EUR.sum():.6f}, "
          f"total {e.cost_million_EUR.sum() + n.cost_million_EUR.sum():.6f}")
display(pd.read_csv(RESULTS / "regionA_ub_edges.csv"))
""")

md("""
### Every benchmark run

Eight methods. Four are deterministic constructions; four are seeded
metaheuristics run on five seeds each.
""")

co(r"""
bench = pd.read_csv(RESULTS / "benchmark_summary_ub.csv")
display(bench)

print("\nmethods that reached the best cost in their region:")
for region, g in bench.groupby("region"):
    best = g.best.min()
    hit = sorted(g.loc[g.best <= best + 1e-9, "method"])
    print(f"  {region}: {best:.6f} reached by {', '.join(hit)}")
""")

md(r"""
### Reproducibility check

The only cell in this notebook that reruns anything. It gives GRASP **10 seconds**
on Region A — a sixth of the 60 s used overnight — and shows it still reaches
**54.949206**, which Gurobi later proved optimal.

Region B is deliberately **not** rerun: its budget was 300 s per seed.
""")

co(r"""
if PROJECT is None:
    print("datasets/ not found -- skipping (run this notebook from a project checkout)")
else:
    I = benchmark.Inst("regionA")
    T = benchmark.grasp(I, 10, 1)              # 10 seconds, seed 1
    sel = benchmark.junction_polish(I, T.S)
    ok, total, energy, cables, pts, _ = benchmark.check(I, T.S, sel)

    saved = summaries["regionA"]["objective_million_EUR"]
    print(f"GRASP 10 s, seed 1 : {total:.6f}")
    print(f"saved 60 s result  : {saved:.6f}")
    print(f"Gurobi proven opt  : 54.949206")
    print(f"valid plan         : {ok}   ({len(pts)} points, {len(cables)} cables, "
          f"{energy:.4f} GWh)")
    print()
    print("MATCHES the saved result" if abs(total - saved) < 1e-6
          else f"DIFFERS by {total - saved:.2e}")
""")

# ---------------------------------------- baseline and bounds
md(r"""
## Comparison with baseline and lower bounds

`combined_bounds_ub.csv` puts four things side by side for each case: the
baseline model on our laptop, the baseline on Peng's machine, our best upper
bound, and the best **certified** lower bound the team has.

The Region B lower bound is **Peng's LB3 with κ = 33/65** (κ is `alpha` in his
`lower_bounds.py`). If his `results/regionB_lower_bounds.json` is present we read
`L_best` straight from it; otherwise we fall back to the value he quoted,
228.944031.
""")

co(r"""
LB_FALLBACK = {"regionA": 54.94920619450376, "regionB": 228.944031}

def certified_lb(region):
    # Peng's L_best if his file is here, else the value he quoted.
    for cand in (RESULTS / f"{region}_lower_bounds.json",
                 (PROJECT / "results" / f"{region}_lower_bounds.json")
                 if PROJECT else None):
        if cand is not None and Path(cand).is_file():
            val = json.loads(Path(cand).read_text()).get("L_best")
            if val is not None:
                return float(val), f"{Path(cand).name} (L_best)"
    return LB_FALLBACK[region], "quoted value (Peng's file not present)"

rowsout = []
for region in ("regionA", "regionB"):
    ub = summaries[region]["objective_million_EUR"]
    lb, src = certified_lb(region)
    rowsout.append(dict(case=region, upper_bound=round(ub, 6),
                        best_lower_bound=round(lb, 6),
                        gap_vs_best_lower_bound=round((ub - lb) / ub, 6),
                        lower_bound_from=src))
gaps = pd.DataFrame(rowsout)
display(gaps)

for r in rowsout:
    print(f"{r['case']}: UB {r['upper_bound']:.6f} | LB {r['best_lower_bound']:.6f} "
          f"| gap_vs_best_lower_bound = {100*r['gap_vs_best_lower_bound']:.2f}%")
""")

co(r"""
combined = pd.read_csv(RESULTS / "combined_bounds_ub.csv")
for _, r in combined.iterrows():
    print(f"=== {r['case']}")
    print(f"  baseline, our laptop   : {r['baseline_our_laptop']}")
    print(f"  baseline, Peng's machine: {r['baseline_peng_machine']}")
    print(f"  our best upper bound   : {r['our_best_upper_bound']}")
    print(f"  best certified LB      : {r['best_certified_lower_bound']}  ({r['lower_bound_name']})")
    print(f"  gap                    : {100*r['gap']:.2f}%\n")
""")

# ------------------------------------------------------------------ Part B
md(r"""
## Part B — cost against landscape impact

Objective `α·cost + (1−α)·impact`, applied with **no normalisation**. `C` and `L`
below are always recomputed on the **true** scales from the original data, never
on the blended scale.

(Here `α` is the Part B weight. Peng's MST coefficient is **κ** — see the note at
the top.)

One thing genuinely differs from Part A: cost is a straight-line distance, so a
degree-2 junction can never pay. Landscape impact is **not** a distance — a
detour around scenic land really can be cheaper than going through it — so for
α < 1 a degree-2 junction *can* be worth using.
""")

co(r"""
partb = pd.read_csv(RESULTS / "partb_summary_ub.csv")
display(partb[["region", "alpha", "cost_million_EUR", "landscape_impact",
               "blended_objective", "turbines", "junctions", "status",
               "lower_bound", "gap", "crosscheck_lower_bound",
               "independently_validated"]])

# Region B's official bound is Peng's LB3 (beta = 66/130, machine M2). Our own
# blended knapsack is carried alongside it as a cross-check: it reproduces his
# LB2 column exactly, which is what makes the stronger LB3 believable.

missing = partb[partb.lower_bound == "NOT AVAILABLE"]
if len(missing):
    print(f"\n{len(missing)} row(s) have no valid full-model lower bound:")
    print(f"  {missing.bound_source.iloc[0]}")
""")

md(r"""
### The knee: what landscape improvement actually costs

Measured against the cheapest plan (α = 1) in each region: how much extra cost
buys how much impact removed, and the ratio.
""")

co(r"""
knee = []
for region, g in partb.groupby("region"):
    g = g.sort_values("alpha")
    base = g[g.alpha == 1.0].iloc[0]
    for _, r in g.iterrows():
        dc = r.cost_million_EUR - base.cost_million_EUR
        dl = base.landscape_impact - r.landscape_impact
        knee.append(dict(region=region, alpha=r.alpha,
                         extra_cost=round(dc, 6),
                         impact_removed=round(dl, 6),
                         impact_removed_per_MEUR=round(dl / dc, 3) if dc > 1e-9 else None))
knee = pd.DataFrame(knee)
display(knee)

print("At the far end of each curve (alpha = 0):")
for region, g in knee.groupby("region"):
    r = g[g.alpha == 0.0].iloc[0]
    print(f"  {region}: +{r.extra_cost:.6f} M EUR removes {r.impact_removed:.6f} "
          f"impact  ->  {r.impact_removed_per_MEUR:.2f} per M EUR")
print("\nLandscape improvement in regionA is about 7x cheaper than in regionB.")
""")

co(r"""
display(Image(filename=str(RESULTS / "figures" / "fig3_partb_tradeoff.png")))
""")

# ------------------------------------------------------------------ figures
md("""
## Figures

All figures are in `results/figures/`. The maps are reconstructed from cable
**costs**, not from supplied coordinates — see the note under the maps.
""")

co(r"""
for png in sorted((RESULTS / "figures").glob("*.png")):
    print(png.name)
    display(Image(filename=str(png)))
""")

md(r"""
### Why the maps are exact

The data gives cable costs, not positions. Classical MDS on the cost matrix of
the non-substation points (cost ÷ 1.3 = km), with each substation then placed by
least squares after removing the fixed +2.8 connection charge, reconstructs both
instances **to machine precision** (MDS stress 1.8e-15 for Region A, 4.4e-16 for
Region B).

That confirms the cost model outright: both instances are exactly planar, every
inter-point cable costs `1.3 × straight-line km`, and every substation
connection costs `2.8 + 1.3 × km`. The maps are therefore the true layouts, up
to rotation, reflection and translation — only orientation and absolute position
are arbitrary.

Existing zero-cost grid links between substations are not drawn, which is why a
substation can look unconnected on a map.
""")

nb["cells"] = C
nb.metadata.kernelspec = {"display_name": "Python 3", "language": "python",
                          "name": "python3"}
nb.metadata.language_info = {"name": "python"}
OUT.parent.mkdir(parents=True, exist_ok=True)
nbf.write(nb, str(OUT))
print(f"wrote {OUT}  ({len(C)} cells)")
