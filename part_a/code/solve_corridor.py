"""Solve a corridor instance, warm-started from a known feasible plan.

Usage:
    python solve_corridor.py regionB_corr065 --ref regionB_term --time 300

The corridor instance contains every cable of the reference plan, so the MIP
start cannot be rejected. Any bound is for the restricted graph only.
"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from project_helpers import export_and_validate
from archive import archive


def read_plan(tag):
    nodes, edges = [], []
    with open(BASE / "results" / f"{tag}_nodes.csv", newline="") as f:
        nodes = [int(r["node_id"]) for r in csv.DictReader(f)]
    with open(BASE / "results" / f"{tag}_edges.csv", newline="") as f:
        edges = [(int(r["u"]), int(r["v"])) for r in csv.DictReader(f)]
    return nodes, edges


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case")
    ap.add_argument("--ref", default="regionB_term", help="plan to warm start from")
    ap.add_argument("--time", type=float, default=300.0)
    ap.add_argument("--model", default="quota_steiner.mod")
    args = ap.parse_args()

    data_file = BASE / "datasets" / args.case / f"{args.case}.dat"
    if not data_file.is_file():
        sys.exit(f"missing instance: {data_file}")

    from amplpy import AMPL
    ampl = AMPL()
    t0 = time.perf_counter()
    ampl.read(str(BASE / args.model))
    ampl.read_data(str(data_file))
    load_s = time.perf_counter() - t0
    nE = int(ampl.get_value("card(E)"))
    nV = int(ampl.get_value("card(V)"))
    print(f"{args.case}: V={nV} E={nE}, generated in {load_s:.2f}s")

    # warm start
    nodes, edges = read_plan(args.ref)
    missing = []
    ampl.eval("param xstart {E} default 0; param zstart {V} default 0;")
    zp = ampl.get_parameter("zstart")
    xp = ampl.get_parameter("xstart")
    zp.set_values({v: 1 for v in nodes})
    present = {(int(u), int(v)) for u, v in
               ampl.get_set("E").get_values().to_list()}
    for u, v in edges:
        if (u, v) in present:
            xp.set_values({(u, v): 1})
        elif (v, u) in present:
            xp.set_values({(v, u): 1})
        else:
            missing.append((u, v))
    if missing:
        print(f"  WARNING: {len(missing)} reference cables are not in this "
              f"instance; the start would be rejected: {missing[:5]}")
    ampl.eval("let {v in V} z[v] := zstart[v];")
    ampl.eval("let {(u,v) in E} x[u,v] := xstart[u,v];")
    started = ampl.get_value("sum {(u,v) in E} c[u,v]*xstart[u,v] "
                             "+ sum {v in V} w[v]*zstart[v]")
    print(f"  MIP start from {args.ref}: {len(nodes)} points, {len(edges)} "
          f"cables, objective {started:.6f}")

    options = ["mip:bestbound=1", "mipgap=0.0001", "outlev=1",
               f"timelim={args.time}", "mip:start=1"]
    ampl.option["solver"] = "gurobi"
    ampl.option["gurobi_options"] = " ".join(options)
    print("  solver options:", ampl.option["gurobi_options"], flush=True)

    t1 = time.perf_counter()
    ampl.solve()
    solve_s = time.perf_counter() - t1
    print("Status:", ampl.get_value("solve_result"))
    print("Solve seconds:", round(solve_s, 2))

    report = export_and_validate(ampl, BASE / "results", args.case)
    report.update(case=args.case, model=args.model, warm_start_from=args.ref,
                  warm_start_objective=started, candidate_edges=nE,
                  candidate_points=nV, solve_seconds=solve_s,
                  model_load_seconds=load_s, time_limit=args.time,
                  solver_options=" ".join(options),
                  bound_valid_for="restricted graph")
    (BASE / "results" / f"{args.case}_summary.json").write_text(
        json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    ampl.close()
    archive(args.case, int(args.time), [f"{args.case}_log.txt"])


if __name__ == "__main__":
    main()
