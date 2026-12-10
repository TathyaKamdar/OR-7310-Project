# OR7310: wind-farm planning with AMPL
# Extracted from start_here.ipynb. Run cell by cell in VS Code ("Run Cell" above each
# "# %%" marker, Shift+Enter) or run the whole file: python run_model.py
# Start with CASE = "tiny", then change to "regionA" or "regionB".

# %% Install dependencies (run once, in a terminal)
# pip install amplpy pandas

# %% Setup
from pathlib import Path
import json
import sys
import time
import pandas as pd
from amplpy import AMPL, add_to_path

print("Python kernel:", sys.executable)
try:
    BASE = Path(__file__).resolve().parent   # running as a script
except NameError:
    BASE = Path.cwd()                        # running as interactive cells
assert (BASE / "quota_steiner.mod").exists(), "Open provided materials as your working folder."
sys.path.insert(0, str(BASE))
from project_helpers import export_and_validate

# Use the AMPL installation supplied for class; change this for your computer.
# If AMPL is already on PATH, set AMPL_FOLDER = None.
AMPL_FOLDER = None   # AMPL + Gurobi installed via pip (amplpy.modules); amplpy finds them
if AMPL_FOLDER is not None:
    add_to_path(AMPL_FOLDER)

# %% Choose an instance
CASE = "regionA"               # "tiny", or any folder name under datasets/
TIME_LIMIT = 300           # seconds; None means no imposed time limit
THREADS = None                # None means solver default

ampl = globals().get("ampl")
if ampl is not None:
    ampl.close()

assert CASE == "tiny" or (BASE / "datasets" / CASE).is_dir()
data_file = (BASE / "tiny.dat" if CASE == "tiny"
             else BASE / "datasets" / CASE / f"{CASE}.dat")
assert data_file.is_file(), f"Missing supplied data file: {data_file}"
print("AMPL data:", data_file)

# %% Load the model
model_load_start = time.perf_counter()
ampl = AMPL()
ampl.read(str(BASE / "quota_steiner.mod"))
ampl.read_data(str(data_file))
ampl.option["solver"] = "gurobi"
options = ["mip:bestbound=1", "mipgap=0.0001", "outlev=1"   ]  #define solver options for Gurobi
if TIME_LIMIT is not None:
    options.append(f"timelim={TIME_LIMIT}")
if THREADS is not None:
    options.append(f"threads={THREADS}")
ampl.option["gurobi_options"] = " ".join(options)
print("Solver options:", ampl.option["gurobi_options"])
print("Vertices:", ampl.get_value("card(V)"))
print("Undirected edges:", ampl.get_value("card(E)"))
model_load_seconds = time.perf_counter() - model_load_start
print("Model/data loading seconds:", round(model_load_seconds, 2))

# %% Solve
start = time.perf_counter()
ampl.solve()
solve_seconds = time.perf_counter() - start
print("Status:", ampl.get_value("solve_result"))
print("Message:", ampl.get_value("solve_message"))
print("Solve seconds:", round(solve_seconds, 2))

# %% Validate and save the selected network
report = export_and_validate(ampl, BASE / "results", CASE)
report["solve_seconds"] = solve_seconds
report["model_load_seconds"] = model_load_seconds
report["time_limit"] = TIME_LIMIT
report["threads"] = THREADS
report["solver_options"] = ampl.option["gurobi_options"]
(BASE / "results" / f"{CASE}_summary.json").write_text(json.dumps(report, indent=2))
print(pd.Series(report))
print(pd.read_csv(BASE / "results" / f"{CASE}_edges.csv").head(10))

# %% Part B: select the supplied landscape data file
landscape_file = None
if CASE == "tiny":
    print("Part B data are supplied for regionA and regionB, not the tiny example.")
else:
    landscape_file = BASE / "datasets" / CASE / f"{CASE}_landscape.dat"
    assert landscape_file.is_file(), f"Missing supplied file: {landscape_file}"
    print("Supplied Part B data:", landscape_file)

# %% Release the AMPL process and its memory when finished
ampl.close()
