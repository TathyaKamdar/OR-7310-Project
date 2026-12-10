"""Re-optimise the cables of a plan with the turbine set fixed.

Usage:
    python cable_polish.py --tag regionA_grasp_s1 --time 600

Region A uses the full graph. Region B uses a restricted network around the
plan, so a Region B bound is a SMALL-MODEL bound and is not valid for the
full problem.
"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from load_data import load_instance
from archive import archive

NEAR_J = 12
DETOUR = 1.3


def region_of(tag):
    for b in ("regionA", "regionB"):
        if tag.startswith(b):
            return b
    raise SystemExit(f"cannot tell the region from tag {tag}")


def find_plan(tag):
    """Return (nodes, edges) for tag from results/plans/ or results/."""
    for d in (BASE / "results" / "plans", BASE / "results"):
        if (d / f"{tag}_nodes.csv").is_file():
            with open(d / f"{tag}_nodes.csv", newline="") as f:
                nodes = [int(r["node_id"]) for r in csv.DictReader(f)]
            with open(d / f"{tag}_edges.csv", newline="") as f:
                edges = [(int(r["u"]), int(r["v"])) for r in csv.DictReader(f)]
            return nodes, edges
    raise SystemExit(f"no plan files for {tag}")


def write_dat(path, pts, cables, F, P, r, Q, w, q):
    with open(path, "w", newline="\n") as f:
        f.write("data;\nparam: E: c :=\n")
        for u, v, c in cables:
            f.write(f"{u} {v} {float(c)!r}\n")
        f.write(";\n")
        f.write("set V := " + " ".join(str(v) for v in pts) + ";\n")
        f.write("set F := " + " ".join(str(v) for v in F) + ";\n")
        f.write("set P := " + " ".join(str(v) for v in P) + ";\n")
        f.write(f"param r := {int(r)};\n")
        f.write(f"param Q := {float(Q)!r};\n")
        f.write("param w :=\n")
        for v in pts:
            f.write(f"{v} {float(w.get(v, 0.0))!r}\n")
        f.write(";\nparam q :=\n")
        for v in P:
            f.write(f"{v} {float(q[v])!r}\n")
        f.write(";\n")


def build_network(tag, inst, nodes, edges):
    """Return (dat_path, points); Region A uses the supplied full file."""
    region = region_of(tag)
    if region == "regionA":
        return BASE / "datasets" / "regionA" / "regionA.dat", list(inst["V"])

    eu, ev, ec = inst["eu"], inst["ev"], inst["ec"]
    V, F, P = inst["V"], inst["F"], inst["P"]
    terminals = set(P) | set(F)
    plan_pts = set(nodes)
    nmax = max(V) + 1
    junctions = np.array([v for v in V if v not in terminals])

    D = {}
    for t in sorted(plan_pts):
        row = np.full(nmax, np.inf)
        m = eu == t
        row[ev[m]] = ec[m]
        m = ev == t
        row[eu[m]] = ec[m]
        row[t] = 0.0
        D[t] = row

    keep_j = set()
    for t in plan_pts:
        order = junctions[np.argsort(D[t][junctions])[:NEAR_J]]
        keep_j.update(int(j) for j in order)
    for u, v in edges:
        cuv = D[u][v]
        inside = (D[u] + D[v] - cuv) <= DETOUR
        keep_j.update(int(j) for j in junctions[inside[junctions]])

    pts = sorted(terminals | plan_pts | keep_j)
    mask = np.zeros(nmax, dtype=bool)
    mask[pts] = True
    sub = mask[eu] & mask[ev]
    cables = [(int(a), int(b), float(c))
              for a, b, c in zip(eu[sub], ev[sub], ec[sub])]
    have = {(a, b) for a, b, _ in cables} | {(b, a) for a, b, _ in cables}
    missing = [e for e in edges if e not in have]
    if missing:
        raise SystemExit(f"warm-start cables missing from network: {missing[:5]}")
    out = BASE / "datasets" / f"{tag}_polish"
    out.mkdir(parents=True, exist_ok=True)
    dat = out / f"{tag}_polish.dat"
    write_dat(dat, pts, cables, F, P, inst["r"], inst["Q"], inst["w"], inst["q"])
    print(f"  polish network: {len(pts)} points ({len(keep_j)} junctions kept), "
          f"{len(cables):,} cables -> {dat.name}", flush=True)
    return dat, pts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--time", type=float, default=600)
    a = ap.parse_args()

    region = region_of(a.tag)
    inst = load_instance(BASE / "datasets" / region / f"{region}.dat")
    nodes, edges = find_plan(a.tag)
    chosen = sorted(set(nodes) & set(inst["P"]))
    print(f"{a.tag}: {len(nodes)} points, {len(edges)} cables, "
          f"{len(chosen)} turbines fixed", flush=True)

    dat, pts = build_network(a.tag, inst, nodes, edges)

    from amplpy import AMPL
    ampl = AMPL()
    t0 = time.perf_counter()
    ampl.read(str(BASE / "quota_steiner.mod"))
    ampl.read_data(str(dat))
    load_s = time.perf_counter() - t0

    chosen_set = set(chosen)
    ptset = set(pts)
    for v in inst["P"]:
        if v in ptset:
            ampl.eval(f"fix z[{v}] := {1 if v in chosen_set else 0};")

    ampl.eval("param xstart {E} default 0;")
    ampl.eval("param zstart {V} default 0;")
    present = {(int(u), int(v)) for u, v in ampl.get_set("E").get_values().to_list()}
    xp = ampl.get_parameter("xstart")
    for u, v in edges:
        key = (u, v) if (u, v) in present else ((v, u) if (v, u) in present else None)
        if key:
            xp.set_values({key: 1})
    ampl.get_parameter("zstart").set_values({v: 1 for v in nodes})
    ampl.eval("let {(u,v) in E} x[u,v] := xstart[u,v];")
    ampl.eval("let {v in V} z[v] := zstart[v];")
    start_obj = float(ampl.get_value("sum {(u,v) in E} c[u,v]*xstart[u,v] "
                                     "+ sum {v in V} w[v]*zstart[v]"))
    print(f"  warm start objective {start_obj:.6f}", flush=True)

    options = ["mip:bestbound=1", "mipgap=0.0001", "outlev=1",
               f"timelim={a.time}", "mip:start=1"]
    ampl.option["solver"] = "gurobi"
    ampl.option["gurobi_options"] = " ".join(options)
    t1 = time.perf_counter()
    ampl.solve()
    solve_s = time.perf_counter() - t1
    print("Status:", ampl.get_value("solve_result"), flush=True)

    from project_helpers import export_and_validate
    tag = f"{a.tag}_polished"
    report = export_and_validate(ampl, BASE / "results", tag)
    report.update(source_plan=a.tag, warm_start_objective=start_obj,
                  improvement=start_obj - report["objective_million_EUR"],
                  solve_seconds=solve_s, model_load_seconds=load_s,
                  time_limit=a.time, solver_options=" ".join(options),
                  bound_valid_for=("original graph" if region == "regionA"
                                   else "restricted graph"))
    (BASE / "results" / f"{tag}_summary.json").write_text(json.dumps(report, indent=2))
    print(f"  polished {report['objective_million_EUR']:.6f} "
          f"(was {start_obj:.6f}, improvement {report['improvement']:.6f}) "
          f"in {solve_s:.1f}s", flush=True)
    ampl.close()
    archive(tag, int(a.time), [])


if __name__ == "__main__":
    main()
