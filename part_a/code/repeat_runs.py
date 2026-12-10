"""Measure run-to-run spread of the baseline and v2 models on Region A.

Usage:
    python repeat_runs.py

Runs each model 3 times at 300 s with identical solver options, one tag per
run so nothing overwrites results/regionA_*, and writes results/repeat_runs.csv.
"""
import json
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from load_data import load_instance
from project_helpers import export_and_validate

CASE = "regionA"
TIME_LIMIT = 300
THREADS = None
REPEATS = 3
OPTIONS = ["mip:bestbound=1", "mipgap=0.0001", "outlev=1", f"timelim={TIME_LIMIT}"]


def min_turbines(q, P, Q):
    total, k = 0.0, 0
    for e in sorted((q[v] for v in P), reverse=True):
        if total >= Q:
            break
        total += e
        k += 1
    return k


def main():
    from amplpy import AMPL
    data_file = BASE / "datasets" / CASE / f"{CASE}.dat"
    inst = load_instance(data_file)
    kmin = min_turbines(inst["q"], inst["P"], inst["Q"])
    print(f"{CASE}: kmin = {kmin} turbines\n", flush=True)

    rows = []
    for model in ("quota_steiner.mod", "quota_steiner_v2.mod"):
        label = "baseline" if model == "quota_steiner.mod" else "v2"
        for rep in range(1, REPEATS + 1):
            tag = f"{CASE}_{label}_r{rep}"
            print(f"===== {tag}  ({model}) =====", flush=True)
            ampl = AMPL()
            t0 = time.perf_counter()
            ampl.read(str(BASE / model))
            ampl.read_data(str(data_file))
            try:
                ampl.param["kmin"] = kmin
            except Exception:
                pass                      # the baseline model has no kmin
            load_s = time.perf_counter() - t0
            ampl.option["solver"] = "gurobi"
            ampl.option["gurobi_options"] = " ".join(OPTIONS)

            t1 = time.perf_counter()
            ampl.solve()
            solve_s = time.perf_counter() - t1
            try:
                report = export_and_validate(ampl, BASE / "results", tag)
            except Exception as exc:
                report = {"status": ampl.get_value("solve_result"),
                          "error": str(exc)}
            report.update(tag=tag, model=model, repeat=rep,
                          solve_seconds=solve_s, model_load_seconds=load_s,
                          time_limit=TIME_LIMIT, threads=THREADS,
                          solver_options=" ".join(OPTIONS))
            (BASE / "results" / f"{tag}_summary.json").write_text(
                json.dumps(report, indent=2))
            rows.append(report)
            print(f"  UB {report.get('objective_million_EUR')}  "
                  f"bound {report.get('best_bound')}  "
                  f"gap {report.get('relative_gap')}  "
                  f"{solve_s:.1f}s\n", flush=True)
            ampl.close()

    out = BASE / "results" / "repeat_runs.csv"
    cols = ["tag", "model", "repeat", "status", "objective_million_EUR",
            "best_bound", "relative_gap", "solve_seconds",
            "model_load_seconds", "independently_validated"]
    with open(out, "w", newline="\n") as f:
        f.write(",".join(cols) + "\n")
        for r in rows:
            f.write(",".join(str(r.get(c, "")) for c in cols) + "\n")

    print("\n===== SPREAD =====")
    for label in ("baseline", "v2"):
        sel = [r for r in rows if label in r["tag"]]
        for field in ("objective_million_EUR", "best_bound", "relative_gap"):
            vals = [r[field] for r in sel if r.get(field) is not None]
            if vals:
                print(f"{label:9s} {field:24s} min {min(vals):.6f}  "
                      f"max {max(vals):.6f}  spread {max(vals)-min(vals):.6f}")
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
