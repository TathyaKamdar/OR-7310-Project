"""Run the baseline model on an instance with a chosen time limit.

Usage:
    python run_baseline.py --case regionA --time 3600

Results are archived to results/runs/. The full regionB instance is refused:
that model runs out of memory.
"""
import argparse, json, sys, time
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from project_helpers import export_and_validate
from archive import archive

ap = argparse.ArgumentParser()
ap.add_argument("--case", required=True)
ap.add_argument("--time", type=float, default=300)
a = ap.parse_args()

if a.case == "regionB":
    sys.exit("refusing: the full regionB model runs out of memory on this machine")

data_file = (BASE / "tiny.dat" if a.case == "tiny"
             else BASE / "datasets" / a.case / f"{a.case}.dat")
if not data_file.is_file():
    sys.exit(f"missing instance: {data_file}")

from amplpy import AMPL
t0 = time.perf_counter()
ampl = AMPL()
ampl.read(str(BASE / "quota_steiner.mod"))
ampl.read_data(str(data_file))
load_s = time.perf_counter() - t0
options = ["mip:bestbound=1", "mipgap=0.0001", "outlev=1", f"timelim={a.time}"]
ampl.option["solver"] = "gurobi"
ampl.option["gurobi_options"] = " ".join(options)
print("AMPL data:", data_file)
print("Solver options:", ampl.option["gurobi_options"])
print("Vertices:", ampl.get_value("card(V)"), "Edges:", ampl.get_value("card(E)"))
print("Model/data loading seconds:", round(load_s, 2), flush=True)

t1 = time.perf_counter()
ampl.solve()
solve_s = time.perf_counter() - t1
print("Status:", ampl.get_value("solve_result"))
print("Message:", ampl.get_value("solve_message"))
print("Solve seconds:", round(solve_s, 2), flush=True)

tag = f"{a.case}_base{int(a.time)}"
report = export_and_validate(ampl, BASE / "results", tag)
report.update(case=a.case, model="quota_steiner.mod", solve_seconds=solve_s,
              model_load_seconds=load_s, time_limit=a.time, threads=None,
              solver_options=" ".join(options))
(BASE / "results" / f"{tag}_summary.json").write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
ampl.close()
archive(tag, int(a.time), [f"{tag}_log.txt"])
