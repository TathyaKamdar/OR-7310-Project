"""Bound-guided upper bounds ("Peng's method for UB").

For each of Peng's lower bounds (LB1, LB2, LB3), take the turbine set its MILP selected (from
<region>_lower_bounds.json), cable it with the minimum spanning tree (exact for junction-free plans),
run the junction polish, check the plan, and save it. Variant "_ls" first applies the drop/swap local search.
Deterministic: no random numbers. Uses Inst, local_search, junction_polish and check from benchmark.py.

Usage:  python lb_to_ub.py <folder with Peng's *_lower_bounds.json> <output folder>
"""
import sys, csv, json, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from benchmark import Inst, local_search, junction_polish, check

peng, out = Path(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
rows = []
for region in ("regionA", "regionB"):
    t0 = time.time(); I = Inst(region); load_s = time.time() - t0
    idx = {pid: k for k, pid in enumerate(I.P)}
    seen = {}
    for b in json.load(open(peng / f"{region}_lower_bounds.json"))["bounds"]:
        name = b["bound"].split()[0]                      # LB1, LB2, LB3 (both LB3 variants pick the same turbines)
        S0 = frozenset(idx[p] for p in b["selected"] if p in idx)
        if name in seen:
            assert seen[name] == S0, f"{region} {name}: the two LB3 variants pick different turbines"; continue
        seen[name] = S0
        for variant in ("", "_ls"):
            t1 = time.time(); S = set(S0)
            if variant: S, _ = local_search(I, S, I.cost(S)); S = set(S)
            term = I.cost(S); sel = junction_polish(I, S)
            ok, total, energy, cables, pts, cost = check(I, S, sel)
            secs = time.time() - t1; tag = f"{region}_peng{name}{variant}"
            with open(out / f"{tag}_nodes.csv", "w", newline="") as fh:
                wr = csv.writer(fh); wr.writerow(["node_id", "cost_million_EUR"])
                for v in sorted(pts): wr.writerow([v, I.d["w"].get(v, 0.0)])
            with open(out / f"{tag}_edges.csv", "w", newline="") as fh:
                wr = csv.writer(fh); wr.writerow(["u", "v", "cost_million_EUR"])
                for a, c in cables:
                    u, v = (a, c) if a < c else (c, a); wr.writerow([u, v, cost[(u, v)]])
            rows.append(dict(region=region, bound=name, local_search=bool(variant), lower_bound=round(b["certified_bound"], 6),
                             terminals_only_cost=round(term, 6), final_cost=round(total, 6), turbines=len(S),
                             junctions=len(sel), energy_GWh=round(energy, 6), check="PASS" if ok else "FAIL",
                             seconds=round(secs, 2), data_load_s=round(load_s, 2), tag=tag))
            print(rows[-1])
with open(out / "bound_guided_results.csv", "w", newline="") as fh:
    wr = csv.DictWriter(fh, list(rows[0])); wr.writeheader(); wr.writerows(rows)
