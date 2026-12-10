"""Shrink an instance to each point's k cheapest cables.

Usage:
    python shrink.py regionA 10

Writes datasets/<region>_k<k>/<region>_k<k>.dat; free grid links are kept.
Known issue: free grid links count against each point's k budget.
A plan from this instance is a valid UPPER bound; its best bound and gap are
SMALL-MODEL values and are NOT a lower bound for the full problem.
"""
import sys
import time
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from load_data import load_instance

ZERO = 1e-12


def keep_k_cheapest(eu, ev, ec, points, k):
    """Return a mask: cable kept if among the k cheapest at either end."""
    order = np.argsort(ec, kind="stable")
    seen = {v: 0 for v in points}
    keep = np.zeros(len(ec), dtype=bool)
    for i in order:
        u, v = int(eu[i]), int(ev[i])
        among_cheapest = seen[u] < k or seen[v] < k
        seen[u] += 1
        seen[v] += 1
        if among_cheapest or ec[i] <= ZERO:
            keep[i] = True
    return keep


def is_connected(points, eu, ev, keep):
    """Return True if the kept cables connect every point."""
    parent = {v: v for v in points}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for i in np.flatnonzero(keep):
        a, b = find(int(eu[i])), find(int(ev[i]))
        if a != b:
            parent[a] = b
    return len({find(v) for v in points}) == 1


def write_dat(inst, eu, ev, ec, keep, path):
    """Write the shrunken instance in the supplied .dat layout (LF endings)."""
    with open(path, "w", newline="\n") as f:
        f.write("data;\n")
        f.write("param: E: c :=\n")
        for i in np.flatnonzero(keep):
            # float() avoids numpy's "np.float64(...)" repr, unreadable by AMPL
            f.write(f"{int(eu[i])} {int(ev[i])} {float(ec[i])!r}\n")
        f.write(";\n")
        f.write("set V := " + " ".join(str(v) for v in inst["V"]) + ";\n")
        f.write("set F := " + " ".join(str(v) for v in inst["F"]) + ";\n")
        f.write("set P := " + " ".join(str(v) for v in inst["P"]) + ";\n")
        f.write(f"param r := {int(inst['r'])};\n")
        f.write(f"param Q := {float(inst['Q'])!r};\n")
        f.write("param w :=\n")
        for v, val in sorted(inst["w"].items()):
            f.write(f"{int(v)} {float(val)!r}\n")
        f.write(";\n")
        f.write("param q :=\n")
        for v, val in sorted(inst["q"].items()):
            f.write(f"{int(v)} {float(val)!r}\n")
        f.write(";\n")


def main():
    if len(sys.argv) != 3:
        sys.exit("usage: python shrink.py <regionA|regionB> <k>")
    region, k = sys.argv[1], int(sys.argv[2])
    source = BASE / "datasets" / region / f"{region}.dat"
    if not source.is_file():
        sys.exit(f"missing instance: {source}")

    t0 = time.perf_counter()
    inst = load_instance(source)
    eu, ev, ec = inst["eu"], inst["ev"], inst["ec"]
    load_s = time.perf_counter() - t0

    t1 = time.perf_counter()
    keep = keep_k_cheapest(eu, ev, ec, inst["V"], k)
    connected = is_connected(inst["V"], eu, ev, keep)
    shrink_s = time.perf_counter() - t1

    tag = f"{region}_k{k}"
    out_dir = BASE / "datasets" / tag
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{tag}.dat"
    t2 = time.perf_counter()
    write_dat(inst, eu, ev, ec, keep, out_path)
    write_s = time.perf_counter() - t2

    kept, total = int(keep.sum()), len(ec)
    free_links = int((ec <= ZERO).sum())
    print(f"{tag}: {len(inst['V'])} points, {len(inst['P'])} turbine sites, "
          f"{len(inst['F'])} substations, quota {inst['Q']}")
    print(f"  cables kept: {kept:,} of {total:,} ({100*kept/total:.2f}%), "
          f"including {free_links} free grid links")
    print(f"  connected: {connected}")
    print(f"  load {load_s:.1f}s | shrink {shrink_s:.1f}s | write {write_s:.1f}s "
          f"| total {time.perf_counter()-t0:.1f}s")
    print(f"  wrote {out_path.relative_to(BASE)}")
    if not connected:
        print("  WARNING: not connected -- the model will be infeasible. Use a larger k.")


if __name__ == "__main__":
    main()
