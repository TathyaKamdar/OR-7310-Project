"""Shared helpers for the method-comparison visuals.

Reads benchmark.py, load_data.py and the existing results from the parent
folder. Nothing outside method_visuals/ is written or modified.
"""
import csv
import json
import platform
import subprocess
import sys
from pathlib import Path

import numpy as np

MV = Path(__file__).resolve().parent.parent
PARENT = MV.parent
sys.path.insert(0, str(PARENT))

RESULTS = PARENT / "results"
TRACES = RESULTS / "traces"
PLANS = RESULTS / "plans"
FIGURES = MV / "figures"
DATA = MV / "data"

from load_data import load_instance

# ---------------------------------------------------------------- reference
# Proven and best-known values, used only as reference lines.
OPTIMUM = {"regionA": 54.949206}                 # proven optimal, full model
BEST_KNOWN = {"regionA": 54.949206, "regionB": 260.014347}
# The traces record cost BEFORE the junction polish, so a pre-polish
# reference line is needed alongside the polished one.
TERMINALS_ONLY_OPTIMUM = {"regionA": 55.125824}
CERTIFIED_LB = {"regionA": 54.949206, "regionB": 228.944031}

SEEDED = ["grasp", "sa", "tabu", "memetic"]
DETERMINISTIC = ["nn", "nn_ls", "greedy", "knapsack"]
METHODS = DETERMINISTIC + SEEDED
BENCH_SEEDS = {1, 2, 3, 4, 5}        # seed 11 is a retry, excluded from the 5-seed sets

# ---------------------------------------------------------------- style
SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK2 = "#52514e"
MUTED = "#a8a7a1"
GRID = "#e6e5e1"

# One fixed colour and marker per method, used in every figure. The four
# seeded metaheuristics take the four primary palette slots; the deterministic
# baselines take neutral and secondary tones. Marker shape repeats the
# distinction so colour is never the only encoding.
COLOUR = {
    "grasp": "#2a78d6", "sa": "#eb6834", "tabu": "#1baf7a", "memetic": "#eda100",
    "nn": "#a8a7a1", "nn_ls": "#52514e", "greedy": "#6250d6", "knapsack": "#b0468c",
}
MARKER = {
    "grasp": "o", "sa": "s", "tabu": "^", "memetic": "D",
    "nn": "v", "nn_ls": "<", "greedy": "P", "knapsack": "X",
}
LABEL = {
    "nn": "NN", "nn_ls": "NN + LS", "greedy": "Greedy", "knapsack": "Knapsack DP",
    "grasp": "GRASP", "sa": "SA", "tabu": "Tabu", "memetic": "Memetic",
}

RC = {
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
    "savefig.facecolor": SURFACE, "font.size": 12,
    "axes.titlesize": 14, "axes.labelsize": 12,
    "xtick.labelsize": 11, "ytick.labelsize": 11, "legend.fontsize": 11,
    "text.color": INK, "axes.labelcolor": INK2, "axes.edgecolor": GRID,
    "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "grid.linestyle": "-", "axes.axisbelow": True,
    "figure.dpi": 200, "savefig.bbox": "tight",
}

KM = 1.3
SUB_FIXED = 2.8

_MACHINE = None
_DATA = {}


def machine():
    """Return the M1 machine descriptor recorded on every result."""
    global _MACHINE
    if _MACHINE is None:
        cpu, ram = "unknown", "unknown"
        try:
            ps = ('$c=Get-CimInstance Win32_Processor; $m=Get-CimInstance '
                  'Win32_ComputerSystem; "{0}|{1}|{2}" -f $c.Name.Trim(), '
                  '$c.NumberOfLogicalProcessors, '
                  '[math]::Round($m.TotalPhysicalMemory/1GB,1)')
            o = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                               capture_output=True, text=True, timeout=60).stdout.strip()
            name, logical, gb = o.split("|")
            cpu, ram = f"{name} ({logical} logical)", f"{gb} GB"
        except Exception:
            pass
        _MACHINE = {"id": "M1", "cpu": cpu, "ram": ram,
                    "os": f"{platform.system()} {platform.release()}",
                    "python": platform.python_version()}
    return _MACHINE


def machine_str():
    m = machine()
    return f"{m['id']} ({m['cpu']}, {m['ram']}, {m['os']}, Python {m['python']})"


def full_data(region):
    """Return the untouched instance dict for a region, loaded once per process."""
    if region not in _DATA:
        _DATA[region] = load_instance(PARENT / "datasets" / region / f"{region}.dat")
    return _DATA[region]


def bench_rows(region=None, include_retries=False):
    """Rows of results/bench_results.csv, retries excluded by default."""
    out = []
    for r in csv.DictReader(open(RESULTS / "bench_results.csv", newline="")):
        if region and r["region"] != region:
            continue
        if not include_retries and r["seed"] and int(r["seed"]) not in BENCH_SEEDS:
            continue
        r["seed_i"] = int(r["seed"]) if r["seed"] else None
        for k in ("search_s", "polish_s", "terminals_only_cost", "final_cost",
                  "energy_GWh"):
            r[k] = float(r[k]) if r[k] else None
        for k in ("turbines", "junctions"):
            r[k] = int(r[k]) if r[k] else None
        out.append(r)
    return out


def trace(tag):
    """Return (times, best terminals-only cost) for one run."""
    p = TRACES / f"{tag}.csv"
    if not p.is_file():
        return [], []
    t, c = [], []
    for r in csv.DictReader(open(p, newline="")):
        t.append(float(r["seconds"]))
        c.append(float(r["best_terminals_only_cost"]))
    return t, c


def step_at(times, costs, grid):
    """Evaluate a step (best-so-far) trace on a time grid."""
    out, j = [], 0
    for g in grid:
        while j + 1 < len(times) and times[j + 1] <= g:
            j += 1
        out.append(costs[j] if times and times[0] <= g else np.nan)
    return np.array(out, dtype=float)


def plan_nodes(tag):
    """Turbine and point ids of an exported plan."""
    p = PLANS / f"{tag}_nodes.csv"
    if not p.is_file():
        return None
    return [int(r["node_id"]) for r in csv.DictReader(open(p, newline=""))]


def plan_edges(tag):
    p = PLANS / f"{tag}_edges.csv"
    if not p.is_file():
        return None
    return [(int(r["u"]), int(r["v"]), float(r["cost_million_EUR"]))
            for r in csv.DictReader(open(p, newline=""))]


def geometry(region):
    """Positions in km by classical MDS on the cost matrix, as in figures.py."""
    import benchmark as B
    I = B.Inst(region)
    F = set(I.F)
    nonF = [v for v in I.V if v not in F]
    ix = [I.idx[v] for v in nonF]
    D = I.C[np.ix_(ix, ix)] / KM
    n = len(nonF)
    J = np.eye(n) - np.ones((n, n)) / n
    Bm = -0.5 * J @ (D ** 2) @ J
    vals, vecs = np.linalg.eigh(Bm)
    k = np.argsort(vals)[::-1][:2]
    X = vecs[:, k] * np.sqrt(np.maximum(vals[k], 0.0))
    pos = {v: X[i] for i, v in enumerate(nonF)}
    for f in I.F:
        row = I.C[I.idx[f], ix]
        ok = np.isfinite(row) & (row > 0)
        if ok.sum() < 3:
            pos[f] = X.mean(axis=0)
            continue
        d = (row[ok] - SUB_FIXED) / KM
        pts = X[ok]
        from scipy.optimize import least_squares
        sol = least_squares(lambda p: np.linalg.norm(pts - p, axis=1) - d,
                            pts[np.argmin(d)])
        pos[f] = sol.x
    return I, pos


def verify_on_full_data(region, pts, cables, total):
    """Recheck a plan against the untouched instance file. (ok, cost, energy, notes)."""
    d = full_data(region)
    full = {}
    for u, v, c in zip(d["eu"], d["ev"], d["ec"]):
        full[(int(u), int(v))] = full[(int(v), int(u))] = float(c)
    notes = []
    cable_cost = 0.0
    for a, b in cables:
        key = (int(a), int(b))
        if key not in full:
            notes.append(f"cable {key} not in full data")
        else:
            cable_cost += full[key]
    pts = set(int(p) for p in pts)
    if not set(int(f) for f in d["F"]) <= pts:
        notes.append("a substation is missing")
    if len(cables) != len(pts) - 1:
        notes.append("not a tree (cables != points - 1)")
    adj = {p: [] for p in pts}
    for a, b in cables:
        adj[int(a)].append(int(b)); adj[int(b)].append(int(a))
    seen, stack = {int(d["r"])}, [int(d["r"])]
    while stack:
        for y in adj[stack.pop()]:
            if y not in seen:
                seen.add(y); stack.append(y)
    if seen != pts:
        notes.append("not connected to the root")
    build = sum(d["w"].get(p, 0.0) for p in pts)
    energy = sum(d["q"].get(p, 0.0) for p in pts)
    recomputed = cable_cost + build
    if abs(recomputed - total) > 1e-6:
        notes.append(f"recomputed {recomputed:.6f} != reported {total:.6f}")
    return (not notes), recomputed, energy, notes


def save(fig, name):
    """Write a figure as PNG and SVG."""
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / f"{name}.png", dpi=200)
    fig.savefig(FIGURES / f"{name}.svg")
    print(f"  {name}.png + .svg", flush=True)


def write_csv(path, cols, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})
    print(f"  wrote {path.relative_to(MV)} ({len(rows)} rows)", flush=True)


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2))
    print(f"  wrote {path.relative_to(MV)}", flush=True)
