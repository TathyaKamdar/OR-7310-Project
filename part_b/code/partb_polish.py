"""Polish a Part B heuristic plan on Region B with the blended objective.

Usage:
    python partb_polish.py --tag regionB_pb_a05_s2 --alpha 0.5 --time 300

Builds a restricted network around the plan and its landscape file, then solves
quota_steiner_partB.mod with the turbines free, warm-started from the plan.
Any bound reported here is a SMALL-MODEL bound, valid for this restricted
network only, never for the full Region B problem.
"""
import argparse
import shutil
import sys
import time
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from load_data import load_instance
from cable_polish import find_plan, write_dat, region_of, NEAR_J, DETOUR
import run_partb_ampl


def build_landscape(region, dst, kept_edges, turbines):
    """Write h for exactly the kept cables and s_turbine for the turbines."""
    src = BASE / "datasets" / region / f"{region}_landscape.dat"
    want = set(kept_edges) | {(v, u) for u, v in kept_edges}
    h_out, s_out, section = [], [], None
    with open(src) as f:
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
                if (u, v) in want:
                    h_out.append((u, v, float(p[2])))
            elif section == "s":
                v = int(p[0])
                if v in turbines:
                    s_out.append((v, float(p[1])))
    with open(dst, "w", newline="\n") as f:
        f.write("data;\nparam h :=\n")
        for u, v, val in h_out:
            f.write(f"{u} {v} {val!r}\n")
        f.write(";\nparam s_turbine :=\n")
        for v, val in s_out:
            f.write(f"{v} {val!r}\n")
        f.write(";\n")
    return len(h_out), len(s_out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--alpha", type=float, required=True)
    ap.add_argument("--time", type=float, default=300)
    a = ap.parse_args()

    region = region_of(a.tag)
    inst = load_instance(BASE / "datasets" / region / f"{region}.dat")

    # find_plan reads results/, so copy the Part B plan files there
    src = BASE / "results" / "partb" / "plans"
    for suffix in ("nodes", "edges"):
        s = src / f"{a.tag}_{suffix}.csv"
        if s.is_file():
            shutil.copy2(s, BASE / "results" / f"{a.tag}_{suffix}.csv")
    nodes, edges = find_plan(a.tag)

    eu, ev, ec = inst["eu"], inst["ev"], inst["ec"]
    V, F, P = inst["V"], inst["F"], inst["P"]
    terminals = set(P) | set(F)
    plan_pts = set(nodes)
    nmax = max(V) + 1
    junctions = np.array([v for v in V if v not in terminals])

    t0 = time.perf_counter()
    D = {}
    for t in sorted(plan_pts):
        row = np.full(nmax, np.inf)
        m = eu == t; row[ev[m]] = ec[m]
        m = ev == t; row[eu[m]] = ec[m]
        row[t] = 0.0
        D[t] = row
    keep_j = set()
    for t in plan_pts:
        keep_j.update(int(j) for j in junctions[np.argsort(D[t][junctions])[:NEAR_J]])
    for u, v in edges:
        inside = (D[u] + D[v] - D[u][v]) <= DETOUR
        keep_j.update(int(j) for j in junctions[inside[junctions]])

    pts = sorted(terminals | plan_pts | keep_j)
    mask = np.zeros(nmax, dtype=bool); mask[pts] = True
    sub = mask[eu] & mask[ev]
    cables = [(int(x), int(y), float(c)) for x, y, c in zip(eu[sub], ev[sub], ec[sub])]
    have = {(x, y) for x, y, _ in cables} | {(y, x) for x, y, _ in cables}
    missing = [e for e in edges if e not in have]
    if missing:
        sys.exit(f"warm-start cables missing from network: {missing[:5]}")

    case = f"{a.tag}_pbpolish"
    out = BASE / "datasets" / case
    out.mkdir(parents=True, exist_ok=True)
    write_dat(out / f"{case}.dat", pts, cables, F, P, inst["r"], inst["Q"],
              inst["w"], inst["q"])
    nh, ns = build_landscape(region, out / f"{case}_landscape.dat",
                             [(x, y) for x, y, _ in cables], set(P))
    print(f"{a.tag}: network {len(pts)} points ({len(keep_j)} junctions), "
          f"{len(cables):,} cables, landscape {nh:,} h / {ns} s "
          f"({time.perf_counter()-t0:.1f}s)", flush=True)

    run_partb_ampl.solve_one(case, a.alpha, a.time, warm=a.tag)


if __name__ == "__main__":
    main()
