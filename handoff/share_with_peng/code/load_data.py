"""Read an AMPL .dat instance (tiny, regionA, regionB) into plain Python / NumPy objects.

Usage (from the 'provided materials' folder):
    python load_data.py                  # runs tiny, regionA and regionB
    python load_data.py tiny.dat         # runs one file
    python load_data.py datasets/regionA/regionA.dat
"""
import sys
from pathlib import Path

import numpy as np


def load_instance(path):
    """Return a dict with the baseline inputs.

    V, F, P : lists of point IDs (all points, substations, turbine sites)
    r, Q    : root substation and energy quota
    eu, ev  : arrays with the two ends of every possible cable
    ec      : array with the cost of every possible cable (same order as eu, ev)
    w, q    : dicts point -> build cost, turbine -> energy (use w.get(v, 0.0))
    """
    text = Path(path).read_text()
    inst = {}
    for stmt in text.split(";"):  # every AMPL statement ends with ';'
        if ":=" not in stmt:
            continue  # skips the leading "data" line
        head, body = stmt.split(":=", 1)
        head = " ".join(head.split())  # normalise spaces
        if head == "set V":
            inst["V"] = [int(t) for t in body.split()]
        elif head == "set F":
            inst["F"] = [int(t) for t in body.split()]
        elif head == "set P":
            inst["P"] = [int(t) for t in body.split()]
        elif head == "param r":
            inst["r"] = int(body)
        elif head == "param Q":
            inst["Q"] = float(body)
        elif head == "param: E: c":  # lines of: u v cost
            a = np.fromstring(body, sep=" ").reshape(-1, 3)
            inst["eu"] = a[:, 0].astype(np.int32)
            inst["ev"] = a[:, 1].astype(np.int32)
            inst["ec"] = a[:, 2]
        elif head in ("param w", "param q"):  # lines of: point value
            a = np.fromstring(body, sep=" ").reshape(-1, 2)
            inst[head[-1]] = {int(k): float(x) for k, x in a}
    return inst


def summary(inst):
    P, F = set(inst["P"]), set(inst["F"])
    junctions = [v for v in inst["V"] if v not in P and v not in F]
    total_q = sum(inst["q"].values())
    print(f"points: {len(inst['V'])} ({len(F)} substations, {len(P)} turbine sites, {len(junctions)} junctions)")
    print(f"possible cables: {len(inst['ec']):,}")
    print(f"root: {inst['r']}, quota: {inst['Q']}")
    print(f"total energy of all turbine sites: {total_q:.1f} GWh (quota is {inst['Q'] / total_q:.0%} of it)")
    print(f"zero-cost cables (the existing grid): {int((inst['ec'] == 0).sum())}")


if __name__ == "__main__":
    here = Path(__file__).parent  # the folder this file sits in
    paths = sys.argv[1:] or [  # no file name given: run all three instances
        here / "tiny.dat",
        here / "datasets/regionA/regionA.dat",
        here / "datasets/regionB/regionB.dat",
    ]
    for p in paths:
        print(f"=== {Path(p).name}")
        summary(load_instance(p))