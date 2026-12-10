"""Shared helpers for the sensitivity analyses.

Imports load_data.py and benchmark.py from the parent folder; nothing there is
modified. All output goes under sensitivity/.
"""
import csv
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

SENS = Path(__file__).resolve().parent.parent
PARENT = SENS.parent
sys.path.insert(0, str(PARENT))

RESULTS = SENS / "results"
FIGURES = SENS / "figures"
LOGS = SENS / "logs"
PLANS = RESULTS / "plans"

import benchmark as B
from load_data import load_instance
from partb_lower_bounds import knapsack_min

BASE_QUOTA = {"regionA": 70.0, "regionB": 300.0}
BASE_COST = {"regionA": 54.949206, "regionB": 260.014347}

_MACHINE = None
_DATA = {}


def full_data(region):
    """Return the untouched instance dict for a region, loaded once per process."""
    if region not in _DATA:
        _DATA[region] = load_instance(PARENT / "datasets" / region / f"{region}.dat")
    return _DATA[region]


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


def inst_with_quota(region, quota):
    """Return a fresh Inst whose quota is set on BOTH the search and the checker."""
    I = B.Inst(region)
    I.Q = float(quota)
    I.d["Q"] = float(quota)
    return I


def grasp_polish(I, budget, seed):
    """Run GRASP then the junction polish; return the full result tuple."""
    t0 = time.time()
    T = B.grasp(I, budget, seed)
    S = T.S
    search_s = time.time() - t0
    t1 = time.time()
    sel = B.junction_polish(I, S)
    polish_s = time.time() - t1
    ok, total, energy, cables, pts, cost = B.check(I, S, sel)
    return dict(S=S, sel=sel, ok=ok, total=total, energy=energy, cables=cables,
                pts=pts, cost=cost, search_s=search_s, polish_s=polish_s,
                turbine_ids=[int(I.P[t]) for t in S],
                method="grasp", seed=seed, budget_s=budget)


def nn_ls(I):
    """Run the deterministic nn_ls construction plus the junction polish."""
    t0 = time.time()
    S0 = B.nearest_neighbour(I)
    S, _ = B.local_search(I, S0, I.cost(S0))
    search_s = time.time() - t0
    t1 = time.time()
    sel = B.junction_polish(I, S)
    polish_s = time.time() - t1
    ok, total, energy, cables, pts, cost = B.check(I, S, sel)
    return dict(S=S, sel=sel, ok=ok, total=total, energy=energy, cables=cables,
                pts=pts, cost=cost, search_s=search_s, polish_s=polish_s,
                turbine_ids=[int(I.P[t]) for t in S],
                method="nn_ls", seed="", budget_s="")


def verify_on_full_data(region, res):
    """Recheck a plan against the untouched instance file. Returns (ok, cost, energy, notes)."""
    d = full_data(region)
    full = {}
    for u, v, c in zip(d["eu"], d["ev"], d["ec"]):
        full[(int(u), int(v))] = full[(int(v), int(u))] = float(c)
    notes = []
    cable_cost = 0.0
    for e in res["cables"]:
        key = (int(e[0]), int(e[1]))
        if key not in full:
            notes.append(f"cable {key} not in full data")
        else:
            cable_cost += full[key]
    pts = set(int(p) for p in res["pts"])
    if not set(int(f) for f in d["F"]) <= pts:
        notes.append("a substation is missing")
    if len(res["cables"]) != len(pts) - 1:
        notes.append("not a tree (cables != points - 1)")
    adj = {p: [] for p in pts}
    for a, b in res["cables"]:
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
    total = cable_cost + build
    if abs(total - res["total"]) > 1e-6:
        notes.append(f"recomputed {total:.6f} != reported {res['total']:.6f}")
    return (not notes), total, energy, notes


def knapsack_lb(region, quota):
    """Exact knapsack lower bound on build cost plus each turbine's cheapest cable."""
    d = full_data(region)
    P = list(d["P"])
    n = max(d["V"]) + 1
    m = np.full(n, np.inf)
    np.minimum.at(m, d["eu"], d["ec"])
    np.minimum.at(m, d["ev"], d["ec"])
    w = np.array([d["w"][v] for v in P])
    q = np.array([d["q"][v] for v in P])
    return float(knapsack_min(w + m[P], q, float(quota)))


def jaccard(a, b):
    """Return the Jaccard overlap of two sets."""
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if (a or b) else 1.0


def save_plan(tag, res):
    """Write a plan's node and edge CSVs under sensitivity/results/plans/."""
    PLANS.mkdir(parents=True, exist_ok=True)
    with open(PLANS / f"{tag}_edges.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["u", "v", "cost_million_EUR"])
        for a, b in res["cables"]:
            u, v = (int(a), int(b)) if a < b else (int(b), int(a))
            w.writerow([u, v, res["cost"][(u, v)]])
    with open(PLANS / f"{tag}_nodes.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["node_id"])
        for p in sorted(int(x) for x in res["pts"]):
            w.writerow([p])


def write_csv(path, cols, rows):
    """Write rows as a CSV with the given column order."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})
    print(f"  wrote {path.relative_to(SENS)} ({len(rows)} rows)", flush=True)


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2))
    print(f"  wrote {path.relative_to(SENS)}", flush=True)
