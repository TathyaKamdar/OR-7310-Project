"""Solve Part B with AMPL and Gurobi: alpha*cost + (1-alpha)*landscape impact.

Usage:
    python run_partb_ampl.py --case regionA --alpha 1 --time 300
    python run_partb_ampl.py --case regionA --alphas 0,0.25,0.5,0.75,1 --time 300

Uses quota_steiner_partB.mod and writes the plan CSVs itself; export_and_validate
checks the objective against a recomputed cost, which is wrong once alpha < 1.
"""
import argparse, json, sys, time
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from archive import archive


COLS = ["case", "alpha", "status", "objective", "C", "L", "small_model_bound",
        "small_model_gap", "energy_GWh", "turbines", "points", "cables",
        "solve_seconds", "time_limit", "warm_start", "tag"]


def append_row(row):
    """Append one result row to results/partb/partb_ampl_results.csv."""
    # Called from solve_one so library callers also get a row.
    import csv as _csv
    out = BASE / "results" / "partb"
    out.mkdir(parents=True, exist_ok=True)
    f = out / "partb_ampl_results.csv"
    new = not f.exists()
    with open(f, "a", newline="\n") as fh:
        if new:
            fh.write(",".join(COLS) + "\n")
        fh.write(",".join(str(row.get(c, "")) for c in COLS) + "\n")


def region_of(case):
    for b in ("regionA", "regionB"):
        if case.startswith(b):
            return b
    return case


def landscape_for(case):
    """Return the landscape .dat matching this instance's edge set."""
    local = BASE / "datasets" / case / f"{case}_landscape.dat"
    if local.is_file():
        return local
    region = region_of(case)
    return BASE / "datasets" / region / f"{region}_landscape.dat"


def solve_one(case, alpha, tlim, warm=None):
    from amplpy import AMPL
    data_file = BASE / "datasets" / case / f"{case}.dat"
    land_file = landscape_for(case)
    for p in (data_file, land_file):
        if not p.is_file():
            sys.exit(f"missing: {p}")

    ampl = AMPL()
    t0 = time.perf_counter()
    ampl.read(str(BASE / "quota_steiner_partB.mod"))
    ampl.read_data(str(data_file))
    ampl.read_data(str(land_file))
    ampl.param["alpha"] = alpha
    load_s = time.perf_counter() - t0
    nV, nE = int(ampl.get_value("card(V)")), int(ampl.get_value("card(E)"))
    print(f"{case} alpha={alpha}: V={nV} E={nE}, generated in {load_s:.2f}s", flush=True)

    if warm:
        import csv as _csv
        with open(BASE / "results" / f"{warm}_nodes.csv", newline="") as fh:
            wn = [int(r["node_id"]) for r in _csv.DictReader(fh)]
        with open(BASE / "results" / f"{warm}_edges.csv", newline="") as fh:
            we = [(int(r["u"]), int(r["v"])) for r in _csv.DictReader(fh)]
        ampl.eval("param xstart {E} default 0; param zstart {V} default 0;")
        ampl.get_parameter("zstart").set_values({v: 1 for v in wn})
        present = {(int(u), int(v)) for u, v in ampl.get_set("E").get_values().to_list()}
        for u, v in we:
            key = (u, v) if (u, v) in present else ((v, u) if (v, u) in present else None)
            if key:
                ampl.get_parameter("xstart").set_values({key: 1})
        ampl.eval("let {v in V} z[v] := zstart[v];")
        ampl.eval("let {(u,v) in E} x[u,v] := xstart[u,v];")
        print(f"  warm start from {warm}: {len(wn)} points, {len(we)} cables", flush=True)

    options = ["mip:bestbound=1", "mipgap=0.0001", "outlev=1", f"timelim={tlim}", "mip:start=1"]
    ampl.option["solver"] = "gurobi"
    ampl.option["gurobi_options"] = " ".join(options)
    t1 = time.perf_counter()
    ampl.solve()
    solve_s = time.perf_counter() - t1

    status = ampl.get_value("solve_result")
    if status in {"infeasible", "unbounded", "failure"}:
        print(f"  NO PLAN: {ampl.get_value('solve_message')}", flush=True)
        ampl.close()
        row = dict(case=case, alpha=alpha, status=status, time_limit=tlim,
                   solve_seconds=solve_s, model_load_seconds=load_s)
        append_row(row)
        return row

    # --- export the plan in the export_and_validate CSV format ---
    tag = f"{case}_pb{str(alpha).replace('.', '')}"
    out = BASE / "results"
    edges = ampl.get_data("{(u,v) in E: x[u,v] > 0.5} c[u,v]").to_pandas()
    nodes = ampl.get_data("{v in V: z[v] > 0.5} w[v]").to_pandas()
    edges.index.names = ["u", "v"]; edges.columns = ["cost_million_EUR"]
    nodes.index.name = "node_id"; nodes.columns = ["cost_million_EUR"]
    edges.to_csv(out / f"{tag}_edges.csv")
    nodes.to_csv(out / f"{tag}_nodes.csv")

    C = float(ampl.get_value("sum {(u,v) in E} c[u,v]*x[u,v] + sum {v in V} w[v]*z[v]"))
    L = float(ampl.get_value("sum {(u,v) in E} h[u,v]*x[u,v] "
                             "+ sum {v in P} s_turbine[v]*z[v]"))
    obj = float(ampl.get_objective("Blended").value())
    bound = float(ampl.get_value("Blended.bestbound"))
    gap = abs(obj - bound) / abs(obj) if obj else None
    energy = float(ampl.get_value("sum {v in P} q[v]*z[v]"))
    nturb = int(ampl.get_value("sum {v in P} z[v]"))
    row = dict(case=case, alpha=alpha, status=status, objective=obj, C=C, L=L,
               small_model_bound=bound, small_model_gap=gap, energy_GWh=energy,
               turbines=nturb, points=len(nodes), cables=len(edges),
               solve_seconds=solve_s, model_load_seconds=load_s,
               time_limit=tlim, warm_start=warm or "", tag=tag,
               solver_options=" ".join(options))
    (out / f"{tag}_summary.json").write_text(json.dumps(row, indent=2))
    print(f"  alpha={alpha}: obj {obj:.6f} | C {C:.6f} | L {L:.6f} | "
          f"bound {bound:.4f} gap {100*gap:.2f}% | {nturb} turbines | {solve_s:.1f}s",
          flush=True)
    ampl.close()
    append_row(row)
    archive(tag, int(tlim), [])
    return row


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    ap.add_argument("--alpha", type=float)
    ap.add_argument("--alphas", help="comma separated, e.g. 0,0.25,0.5,0.75,1")
    ap.add_argument("--time", type=float, default=300)
    ap.add_argument("--warm", help="results/<tag> plan to warm start from")
    a = ap.parse_args()
    alphas = ([float(s) for s in a.alphas.split(",")] if a.alphas
              else [a.alpha if a.alpha is not None else 1.0])
    for al in alphas:
        try:
            solve_one(a.case, al, a.time, a.warm)
        except Exception as exc:
            print(f"  FAILED alpha={al}: {exc}", flush=True)
    print(f"wrote {BASE / 'results' / 'partb' / 'partb_ampl_results.csv'}")
