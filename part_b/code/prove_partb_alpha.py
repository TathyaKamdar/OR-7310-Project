"""Job 3: try to close the gap on one Part B weighted-sum point.

Re-solves the SAME model run_partb_ampl.py uses - quota_steiner_partB.mod, with
the region's data and landscape files - at one alpha, warm-started from the plan
already on disk, with mipgap driven to 0 so that a proof is possible.

Nothing supplied is modified: the model file is read, not edited, and the new
plan is written under a tag of its own so the existing one survives.

Usage:
    python prove_partb_alpha.py --case regionA --alpha 0.75 --time 2700 --warm regionA_pb075
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent


def load_plan(tag):
    import csv
    with open(BASE / "results" / f"{tag}_nodes.csv", newline="") as fh:
        nodes = [int(r["node_id"]) for r in csv.DictReader(fh)]
    with open(BASE / "results" / f"{tag}_edges.csv", newline="") as fh:
        edges = [(int(r["u"]), int(r["v"])) for r in csv.DictReader(fh)]
    return nodes, edges


def branching_nodes(ampl, message):
    """Gurobi's node count, whichever way this driver exposes it."""
    for expr in ("Blended.nodes", "_solve_nodes"):
        try:
            v = ampl.get_value(expr)
            if v is not None:
                return int(v)
        except Exception:
            pass
    m = re.search(r"([\d,]+)\s+branch(?:ing|-and-cut)?\s+nodes", message or "", re.I)
    return int(m.group(1).replace(",", "")) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", default="regionA")
    ap.add_argument("--alpha", type=float, default=0.75)
    ap.add_argument("--time", type=float, default=2700)
    ap.add_argument("--warm", default=None)
    ap.add_argument("--tag", default=None)
    a = ap.parse_args()

    from amplpy import AMPL
    data_file = BASE / "datasets" / a.case / f"{a.case}.dat"
    land_file = BASE / "datasets" / a.case / f"{a.case}_landscape.dat"
    for p in (data_file, land_file):
        if not p.is_file():
            sys.exit(f"missing: {p}")

    ampl = AMPL()
    t0 = time.perf_counter()
    ampl.read(str(BASE / "quota_steiner_partB.mod"))
    ampl.read_data(str(data_file))
    ampl.read_data(str(land_file))
    ampl.param["alpha"] = a.alpha
    load_s = time.perf_counter() - t0
    print(f"{a.case} alpha={a.alpha}: V={int(ampl.get_value('card(V)'))} "
          f"E={int(ampl.get_value('card(E)'))}, generated in {load_s:.2f}s", flush=True)

    if a.warm:
        wn, we = load_plan(a.warm)
        ampl.eval("param xstart {E} default 0; param zstart {V} default 0;")
        ampl.get_parameter("zstart").set_values({v: 1 for v in wn})
        present = {(int(u), int(v)) for u, v in ampl.get_set("E").get_values().to_list()}
        for u, v in we:
            key = (u, v) if (u, v) in present else ((v, u) if (v, u) in present else None)
            if key:
                ampl.get_parameter("xstart").set_values({key: 1})
        ampl.eval("let {v in V} z[v] := zstart[v];")
        ampl.eval("let {(u,v) in E} x[u,v] := xstart[u,v];")
        print(f"  MIP start from {a.warm}: {len(wn)} points, {len(we)} cables", flush=True)

    options = ["mip:bestbound=1", "mipgap=0", "outlev=1", f"timelim={a.time}", "mip:start=1"]
    ampl.option["solver"] = "gurobi"
    ampl.option["gurobi_options"] = " ".join(options)
    t1 = time.perf_counter()
    ampl.solve()
    solve_s = time.perf_counter() - t1

    status = ampl.get_value("solve_result")
    message = ampl.get_value("solve_message")
    obj = float(ampl.get_objective("Blended").value())
    bound = float(ampl.get_value("Blended.bestbound"))
    gap = abs(obj - bound) / abs(obj) if obj else None
    C = float(ampl.get_value("sum {(u,v) in E} c[u,v]*x[u,v] + sum {v in V} w[v]*z[v]"))
    L = float(ampl.get_value("sum {(u,v) in E} h[u,v]*x[u,v] + sum {v in P} s_turbine[v]*z[v]"))
    energy = float(ampl.get_value("sum {v in P} q[v]*z[v]"))
    nturb = int(ampl.get_value("sum {v in P} z[v]"))
    nodes_n = branching_nodes(ampl, message)

    tag = a.tag or f"{a.case}_pb{str(a.alpha).replace('.', '')}_proof"
    out = BASE / "results"
    edges = ampl.get_data("{(u,v) in E: x[u,v] > 0.5} c[u,v]").to_pandas()
    nodes = ampl.get_data("{v in V: z[v] > 0.5} w[v]").to_pandas()
    edges.index.names = ["u", "v"]; edges.columns = ["cost_million_EUR"]
    nodes.index.name = "node_id"; nodes.columns = ["cost_million_EUR"]
    edges.to_csv(out / f"{tag}_edges.csv")
    nodes.to_csv(out / f"{tag}_nodes.csv")

    row = dict(case=a.case, alpha=a.alpha, status=status, objective=obj, C=C, L=L,
               best_bound=bound, gap=gap, energy_GWh=energy, turbines=nturb,
               points=len(nodes), cables=len(edges), branching_nodes=nodes_n,
               solve_seconds=solve_s, model_load_seconds=load_s, time_limit=a.time,
               warm_start=a.warm or "", tag=tag, machine="M1",
               solver_options=" ".join(options), solve_message=message)
    (out / f"{tag}_summary.json").write_text(json.dumps(row, indent=2))
    ampl.close()
    print(f"\n  status      {status}")
    print(f"  objective   {obj:.6f}")
    print(f"  best bound  {bound:.6f}")
    print(f"  gap         {100 * gap:.6f}%")
    print(f"  nodes       {nodes_n}")
    print(f"  time        {solve_s:.1f}s of {a.time}s")
    print(f"  C {C:.6f}  L {L:.6f}  turbines {nturb}")
    print(f"  wrote results/{tag}_nodes.csv, _edges.csv, _summary.json")


if __name__ == "__main__":
    main()
