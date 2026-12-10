"""OR7310 Part A -- improved solve: candidate-cable pruning + valid inequalities.

    python solve_improved.py regionA            # full cable set, improved model
    python solve_improved.py regionB --knn 10   # restrict to 10 nearest neighbours
    python solve_improved.py regionA --knn 10 --time 300

Pruning keeps, for every point, its k cheapest cables, plus a minimum spanning
tree so the candidate graph stays connected. The result is a restriction of the
original problem: its optimum is a valid UPPER bound on the true optimum, but
its lower bound applies only to the restricted graph. Run Region A both ways to
check that the restriction does not cost anything before trusting it on B.
"""
import argparse
import heapq
import json
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from load_and_paths import load_instance
from project_helpers import export_and_validate


def min_turbines(q, P, Q):
    """Fewest turbines that can meet the quota: take the most productive first."""
    total, k = 0.0, 0
    for e in sorted((q[v] for v in P), reverse=True):
        if total >= Q:
            break
        total += e
        k += 1
    return k


def spanning_tree_edges(V, adj):
    """Prim minimum spanning tree, as a set of normalised (u,v) pairs."""
    start = V[0]
    seen = {start}
    heap = [(c, start, v) for v, c in adj[start]]
    heapq.heapify(heap)
    tree = set()
    while heap and len(seen) < len(V):
        c, u, v = heapq.heappop(heap)
        if v in seen:
            continue
        seen.add(v)
        tree.add((min(u, v), max(u, v)))
        for nxt, cost in adj[v]:
            if nxt not in seen:
                heapq.heappush(heap, (cost, v, nxt))
    return tree


def prune_edges(inst, k):
    """k nearest neighbours per vertex, unioned with a minimum spanning tree."""
    V, adj = inst["V"], inst["adj"]
    keep = set()
    for v in V:
        for u, c in sorted(adj[v], key=lambda t: t[1])[:k]:
            keep.add((min(u, v), max(u, v)))
    keep |= spanning_tree_edges(V, adj)
    return keep


def write_dat(inst, keep, path):
    """Write an AMPL data file holding only the kept cables (LF line endings)."""
    edges = inst["edges"]
    with open(path, "w", newline="\n") as f:
        f.write("data;\nparam: E: c :=\n")
        for u, v in sorted(keep):
            cost = edges.get((u, v), edges.get((v, u)))
            f.write(f"{u} {v} {cost!r}\n")
        f.write(";\n")
        f.write("set V := " + " ".join(str(v) for v in inst["V"]) + ";\n")
        f.write("set F := " + " ".join(str(v) for v in inst["F"]) + ";\n")
        f.write("set P := " + " ".join(str(v) for v in inst["P"]) + ";\n")
        f.write(f"param r := {inst['r']};\n")
        f.write(f"param Q := {inst['Q']!r};\n")
        f.write("param w :=\n")
        for v, val in sorted(inst["w"].items()):
            f.write(f"{v} {val!r}\n")
        f.write(";\nparam q :=\n")
        for v, val in sorted(inst["q"].items()):
            f.write(f"{v} {val!r}\n")
        f.write(";\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case", choices=["tiny", "regionA", "regionB"])
    ap.add_argument("--knn", type=int, default=None,
                    help="keep k cheapest cables per point (default: keep all)")
    ap.add_argument("--time", type=float, default=300.0, help="solver time limit, seconds")
    ap.add_argument("--threads", type=int, default=None)
    ap.add_argument("--gap", type=float, default=0.0001)
    ap.add_argument("--model", default="quota_steiner_v2.mod")
    args = ap.parse_args()

    source = (BASE / "tiny.dat" if args.case == "tiny"
              else BASE / "datasets" / args.case / f"{args.case}.dat")
    tag = args.case if args.knn is None else f"{args.case}_knn{args.knn}"

    print(f"Loading {source} ...")
    t0 = time.perf_counter()
    inst = load_instance(source)
    print(f"  {len(inst['V'])} points, {len(inst['edges'])} cables "
          f"({time.perf_counter()-t0:.1f}s)")

    # Junctions must be cost-free for the junction-leaf cut in the model to be valid.
    junctions = set(inst["V"]) - set(inst["P"]) - set(inst["F"])
    costly = [v for v in junctions if inst["w"].get(v, 0.0) > 0]
    assert not costly, f"JunctionDegree cut invalid: junctions with w>0: {costly[:5]}"

    kmin = min_turbines(inst["q"], inst["P"], inst["Q"])
    print(f"  quota {inst['Q']} GWh needs at least {kmin} of {len(inst['P'])} turbines")

    if args.knn is None:
        data_file = source
    else:
        keep = prune_edges(inst, args.knn)
        data_file = BASE / "results" / f"{tag}.dat"
        data_file.parent.mkdir(parents=True, exist_ok=True)
        write_dat(inst, keep, data_file)
        print(f"  pruned to {len(keep)} cables "
              f"({100*len(keep)/len(inst['edges']):.2f}% of original) -> {data_file.name}")

    from amplpy import AMPL
    ampl = AMPL()
    t0 = time.perf_counter()
    ampl.read(str(BASE / args.model))
    ampl.read_data(str(data_file))
    try:                       # absent when running the unmodified baseline model
        ampl.param["kmin"] = kmin
    except Exception:
        print("  (model has no kmin parameter; knapsack cut not applied)")
    load_seconds = time.perf_counter() - t0
    print(f"Model+data generated in {load_seconds:.1f}s; "
          f"V={ampl.get_value('card(V)')} E={ampl.get_value('card(E)')}")

    ampl.option["solver"] = "gurobi"
    options = ["mip:bestbound=1", f"mipgap={args.gap}"]
    if args.time:
        options.append(f"timelim={args.time}")
    if args.threads:
        options.append(f"threads={args.threads}")
    ampl.option["gurobi_options"] = " ".join(options)
    print("Solver options:", ampl.option["gurobi_options"])

    t0 = time.perf_counter()
    ampl.solve()
    solve_seconds = time.perf_counter() - t0
    print("Status:", ampl.get_value("solve_result"))
    print("Solve seconds:", round(solve_seconds, 2))

    report = export_and_validate(ampl, BASE / "results", tag)
    report.update(case=args.case, model=args.model, knn=args.knn, kmin=kmin,
                  candidate_edges=int(ampl.get_value("card(E)")),
                  solve_seconds=solve_seconds, model_load_seconds=load_seconds,
                  time_limit=args.time, threads=args.threads,
                  solver_options=ampl.option["gurobi_options"],
                  bound_valid_for=("restricted graph" if args.knn else "original graph"))
    (BASE / "results" / f"{tag}_summary.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    ampl.close()


if __name__ == "__main__":
    main()
