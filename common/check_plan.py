"""Verify an exported plan against the FULL original instance data.

Usage:
    python check_plan.py tiny
    python check_plan.py regionA_k10 regionA_k20
    python check_plan.py regionA --backup      # read results_backup/ instead

Checks:
  1. every cable exists in the full data, at the same cost
  2. both ends of every cable are plan points
  3. every fixed substation is in the plan
  4. every point reaches the root
  5. cables = points - 1 (with 4, a tree)
  6. turbine energy is at least the quota Q
  7. recomputed cost equals the solver objective
"""
import csv
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from load_data import load_instance

TOL = 1e-6


def region_of(case):
    """Map a run tag back to the ORIGINAL instance it must be checked against."""
    if case.startswith("tiny"):
        return "tiny"
    for base in ("regionA", "regionB"):
        if case.startswith(base):
            return base
    return case


def source_path(case):
    region = region_of(case)
    return BASE / "tiny.dat" if region == "tiny" else BASE / "datasets" / region / f"{region}.dat"


def landscape_path(case):
    region = region_of(case)
    return BASE / "datasets" / region / f"{region}_landscape.dat"


def load_landscape(case, wanted_edges, wanted_turbines):
    """Read the plan's cable h and turbine s_turbine from the FULL landscape file.

    Returns (h, s), or (None, None) if the region has no landscape file.
    """
    path = landscape_path(case)
    if not path.is_file():
        return None, None
    want_e = set(wanted_edges) | {(v, u) for u, v in wanted_edges}
    want_t = set(wanted_turbines)
    h, s, section = {}, {}, None
    with open(path) as f:
        for raw in f:
            line = raw.strip()
            if not line or line == "data;":
                continue
            if line.startswith("param h"):
                section = "h"; continue
            if line.startswith("param s_turbine"):
                section = "s"; continue
            if line == ";":
                section = None; continue
            p = line.split()
            if section == "h":
                u, v = int(p[0]), int(p[1])
                if (u, v) in want_e:
                    h[(u, v)] = float(p[2])
            elif section == "s":
                v = int(p[0])
                if v in want_t:
                    s[v] = float(p[1])
    return h, s


def read_plan(results_dir, case):
    """Return (points, cables) from the exported CSVs. cables: {(u,v): cost}."""
    points = {}
    with open(results_dir / f"{case}_nodes.csv", newline="") as f:
        for row in csv.DictReader(f):
            points[int(row["node_id"])] = float(row["cost_million_EUR"])
    cables = {}
    with open(results_dir / f"{case}_edges.csv", newline="") as f:
        for row in csv.DictReader(f):
            cables[(int(row["u"]), int(row["v"]))] = float(row["cost_million_EUR"])
    return points, cables


def connected_to_root(points, cables, root):
    """Count the points reachable from the root over the plan's own cables."""
    nbr = {v: [] for v in points}
    for u, v in cables:
        if u in nbr and v in nbr:
            nbr[u].append(v)
            nbr[v].append(u)
    if root not in nbr:
        return 0
    seen, stack = {root}, [root]
    while stack:
        for nxt in nbr[stack.pop()]:
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return len(seen)


def check(case, inst, results_dir):
    """Verify one plan. Returns a dict of findings; 'passed' is the verdict."""
    points, cables = read_plan(results_dir, case)
    full = {(int(u), int(v)): float(c)
            for u, v, c in zip(inst["eu"], inst["ev"], inst["ec"])}
    F, P, Q, r = set(inst["F"]), set(inst["P"]), inst["Q"], inst["r"]
    w, q = inst["w"], inst["q"]
    problems = []

    # 1 + 2: cables exist, are priced correctly, and join two plan points
    unknown = priced_wrong = dangling = 0
    cable_cost = 0.0
    for (u, v), c in cables.items():
        true_cost = full.get((u, v), full.get((v, u)))
        if true_cost is None:
            unknown += 1
        elif abs(true_cost - c) > TOL:
            priced_wrong += 1
        if u not in points or v not in points:
            dangling += 1
        cable_cost += c
    if unknown:
        problems.append(f"{unknown} cable(s) do not exist in the full data")
    if priced_wrong:
        problems.append(f"{priced_wrong} cable(s) priced differently from the full data")
    if dangling:
        problems.append(f"{dangling} cable(s) touch a point not in the plan")

    # 3: substations present
    missing = sorted(F - set(points))
    if missing:
        problems.append(f"substations missing from the plan: {missing}")

    # 4 + 5: connected to the root, and a tree
    reached = connected_to_root(points, cables, r)
    if reached != len(points):
        problems.append(f"only {reached} of {len(points)} points reach the root {r}")
    if len(cables) != len(points) - 1:
        problems.append(f"{len(cables)} cables for {len(points)} points "
                        f"(a tree needs {len(points)-1})")

    # 6: quota
    chosen = sorted(set(points) & P)
    energy = sum(q[v] for v in chosen)
    if energy + TOL < Q:
        problems.append(f"energy {energy:.4f} is below the quota {Q}")

    # 7: cost rebuilt from the original data
    build_cost = sum(w.get(v, 0.0) for v in points)
    recomputed = cable_cost + build_cost
    summary_file = results_dir / f"{case}_summary.json"
    objective = None
    if summary_file.is_file():
        objective = json.loads(summary_file.read_text()).get("objective_million_EUR")
        if objective is not None and abs(recomputed - objective) > 1e-5 * max(1, abs(objective)):
            problems.append(f"recomputed cost {recomputed:.6f} "
                            f"differs from solver objective {objective:.6f}")

    # Part B: landscape impact L, recomputed from the FULL original files
    h, s = load_landscape(case, cables.keys(), chosen)
    cable_impact = turbine_impact = L = None
    if h is not None:
        missing_h = [e for e in cables if e not in h and (e[1], e[0]) not in h]
        if missing_h:
            problems.append(f"{len(missing_h)} cable(s) have no landscape value h")
        cable_impact = sum(h.get(e, h.get((e[1], e[0]), 0.0)) for e in cables)
        turbine_impact = sum(s.get(v, 0.0) for v in chosen)
        L = cable_impact + turbine_impact

    return {
        "case": case, "points": len(points), "cables": len(cables),
        "turbines": len(chosen), "energy_GWh": energy, "quota_GWh": Q,
        "cable_cost": cable_cost, "build_cost": build_cost,
        "recomputed_cost": recomputed, "solver_objective": objective,
        "C": recomputed, "L": L,
        "cable_impact": cable_impact, "turbine_impact": turbine_impact,
        "passed": not problems, "problems": problems,
    }


def main():
    argv = sys.argv[1:]
    args = [a for a in argv if not a.startswith("-")]
    results_dir = BASE / ("results_backup" if "--backup" in argv else "results")
    # --dir <path> changes only where plan CSVs are read; reference data is fixed.
    if "--dir" in argv:
        where = argv[argv.index("--dir") + 1]
        results_dir = Path(where) if Path(where).is_absolute() else BASE / where
        args = [a for a in args if a != where]
    if not args:
        sys.exit(__doc__)
    if not results_dir.is_dir():
        sys.exit(f"no such directory: {results_dir}")

    cache = {}
    worst = 0
    for case in args:
        region = region_of(case)
        if region not in cache:
            print(f"loading full original data for {region} ...", flush=True)
            cache[region] = load_instance(source_path(case))
        res = check(case, cache[region], results_dir)

        print(f"\n--- {case}  ({results_dir.name}/)")
        print(f"  points {res['points']}, cables {res['cables']}, "
              f"turbines {res['turbines']}")
        print(f"  energy {res['energy_GWh']:.4f} GWh vs quota {res['quota_GWh']} "
              f"-> {'OK' if res['energy_GWh'] + TOL >= res['quota_GWh'] else 'SHORT'}")
        print(f"  cables {res['cable_cost']:.6f} + turbines {res['build_cost']:.6f} "
              f"= {res['recomputed_cost']:.6f}")
        if res["solver_objective"] is not None:
            print(f"  solver objective            = {res['solver_objective']:.6f}")
        if res["L"] is not None:
            print(f"  C (cost)      = {res['C']:.6f} M EUR")
            print(f"  L (landscape) = {res['L']:.6f}  "
                  f"(cables {res['cable_impact']:.6f} + turbines {res['turbine_impact']:.6f})")
        if res["passed"]:
            print("  VERDICT: PASS -- a valid plan for the FULL original instance")
        else:
            worst = 1
            print("  VERDICT: FAIL")
            for p in res["problems"]:
                print(f"    - {p}")
    sys.exit(worst)


if __name__ == "__main__":
    main()
