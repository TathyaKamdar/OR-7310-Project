"""Aggregate benchmark and Part B results into summary tables.

Usage:
    python summarize.py

Outputs:
    results/summary_benchmark.csv
    results/summary_partb.csv

Bounds derived from restricted networks are flagged in the bound_validity
column and are not valid for the full instance.
"""
import csv
import json
import statistics as st
from pathlib import Path

BASE = Path(__file__).resolve().parent
RES = BASE / "results"

METHOD_ORDER = ["nn", "nn_ls", "greedy", "knapsack", "grasp", "sa", "tabu", "memetic"]
SEEDED = {"grasp", "sa", "tabu", "memetic"}


def num(x, default=None):
    """Return x as a float, or default if it is not numeric."""
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def summarize_benchmark():
    """Write per-region, per-method benchmark statistics."""
    f = RES / "bench_results.csv"
    if not f.is_file():
        print("no bench_results.csv")
        return []
    rows = list(csv.DictReader(open(f, newline="")))

    groups = {}
    for r in rows:
        groups.setdefault((r["region"], r["method"]), []).append(r)

    out = []
    for (region, method), g in sorted(
            groups.items(),
            key=lambda kv: (kv[0][0], METHOD_ORDER.index(kv[0][1])
                            if kv[0][1] in METHOD_ORDER else 99)):
        costs = [num(r["final_cost"]) for r in g if r["check"] == "PASS"
                 and num(r["final_cost"]) is not None]
        term = [num(r["terminals_only_cost"]) for r in g if r["check"] == "PASS"
                and num(r["terminals_only_cost"]) is not None]
        times = [num(r["search_s"], 0.0) + num(r["polish_s"], 0.0) for r in g]
        best_row = min((r for r in g if r["check"] == "PASS"),
                       key=lambda r: num(r["final_cost"], 9e9), default=None)
        if not costs:
            continue
        out.append(dict(
            region=region,
            method=method,
            runs=len(g),
            passed=sum(1 for r in g if r["check"] == "PASS"),
            seeded="yes" if method in SEEDED else "no",
            best=round(min(costs), 6),
            mean=round(st.mean(costs), 6),
            worst=round(max(costs), 6),
            spread=round(max(costs) - min(costs), 6),
            best_terminals_only=round(min(term), 6) if term else "",
            junction_gain=round(min(term) - min(costs), 6) if term else "",
            turbines=best_row["turbines"] if best_row else "",
            junctions=best_row["junctions"] if best_row else "",
            mean_seconds=round(st.mean(times), 2),
            best_tag=best_row["tag"] if best_row else "",
        ))

    cols = ["region", "method", "runs", "passed", "seeded", "best", "mean",
            "worst", "spread", "best_terminals_only", "junction_gain",
            "turbines", "junctions", "mean_seconds", "best_tag"]
    with open(RES / "summary_benchmark.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        w.writerows(out)
    print(f"summary_benchmark.csv: {len(out)} rows")
    return out


def ampl_partb_rows():
    """Return AMPL Part B rows: Region A from the CSV, Region B from the polish JSONs."""
    rows = []
    f = RES / "partb" / "partb_ampl_results.csv"
    if f.is_file():
        for r in csv.DictReader(open(f, newline="")):
            if "pbpolish" in r["case"]:
                continue
            rows.append(dict(region="regionA", alpha=num(r["alpha"]),
                             status=r["status"], objective=num(r["objective"]),
                             C=num(r["C"]), L=num(r["L"]),
                             bound=num(r["small_model_bound"]),
                             gap=num(r["small_model_gap"]),
                             network="FULL GRAPH", tag=r["tag"]))
    for p in sorted(RES.glob("*pbpolish*_summary.json")):
        r = json.loads(p.read_text())
        rows.append(dict(region="regionB", alpha=num(r["alpha"]),
                         status=r["status"], objective=num(r["objective"]),
                         C=num(r["C"]), L=num(r["L"]),
                         bound=num(r["small_model_bound"]),
                         gap=num(r["small_model_gap"]),
                         network="RESTRICTED (small-model bound)",
                         tag=r.get("tag", p.stem)))
    return rows


def summarize_partb():
    """Write per-region, per-alpha Part B results with matching AMPL rows."""
    f = RES / "partb" / "partb_results.csv"
    heur = list(csv.DictReader(open(f, newline=""))) if f.is_file() else []
    ampl = {(r["region"], r["alpha"]): r for r in ampl_partb_rows()}

    groups = {}
    for r in heur:
        groups.setdefault((r["region"], num(r["alpha"])), []).append(r)

    out = []
    for (region, alpha), g in sorted(groups.items()):
        ok = [r for r in g if r["check"] == "PASS"]
        if not ok:
            continue
        best = min(ok, key=lambda r: num(r["objective"]))
        objs = [num(r["objective"]) for r in ok]
        a = ampl.get((region, alpha))
        out.append(dict(
            region=region,
            alpha=alpha,
            seeds=len(g),
            passed=len(ok),
            heur_C=round(num(best["C"]), 6),
            heur_L=round(num(best["L"]), 6),
            heur_objective=round(num(best["objective"]), 6),
            heur_spread=round(max(objs) - min(objs), 6),
            heur_turbines=best["turbines"],
            heur_junctions=best["junctions"],
            ampl_status=a["status"] if a else "",
            ampl_objective=round(a["objective"], 6) if a else "",
            ampl_C=round(a["C"], 6) if a else "",
            ampl_L=round(a["L"], 6) if a else "",
            ampl_bound=round(a["bound"], 6) if a else "",
            ampl_gap_pct=round(100 * a["gap"], 4) if a else "",
            bound_validity=a["network"] if a else "",
            improvement=round(num(best["objective"]) - a["objective"], 6)
                        if a else "",
            best_tag=best["tag"],
        ))

    cols = ["region", "alpha", "seeds", "passed", "heur_C", "heur_L",
            "heur_objective", "heur_spread", "heur_turbines", "heur_junctions",
            "ampl_status", "ampl_objective", "ampl_C", "ampl_L", "ampl_bound",
            "ampl_gap_pct", "bound_validity", "improvement", "best_tag"]
    with open(RES / "summary_partb.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        w.writerows(out)
    print(f"summary_partb.csv: {len(out)} rows")
    return out


def show(rows, cols, title):
    """Print rows as a fixed-width table."""
    if not rows:
        return
    print(f"\n=== {title} ===")
    width = {c: max(len(c), max(len(str(r.get(c, ""))) for r in rows)) for c in cols}
    print("  ".join(c.ljust(width[c]) for c in cols))
    for r in rows:
        print("  ".join(str(r.get(c, "")).ljust(width[c]) for c in cols))


if __name__ == "__main__":
    b = summarize_benchmark()
    p = summarize_partb()
    show(b, ["region", "method", "passed", "best", "mean", "worst", "spread",
             "turbines", "junctions", "mean_seconds"], "Part A benchmark")
    show(p, ["region", "alpha", "heur_C", "heur_L", "heur_objective",
             "ampl_status", "ampl_objective", "ampl_bound", "ampl_gap_pct",
             "bound_validity"], "Part B")
