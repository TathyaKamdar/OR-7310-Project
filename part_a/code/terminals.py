"""Build the terminals-only instance: drop every junction.

Usage:
    python terminals.py regionA

Keeps the turbine sites, the substations and every cable between them, so any
plan found here is legal for the full problem and gives a valid upper bound.
Also writes the matching Part B landscape file for the kept cables.
"""
import sys
import time
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from load_data import load_instance

ZERO = 1e-12


def write_dat(inst, kept, path):
    """Write the terminals-only instance; kept maps (u,v) to cable cost."""
    with open(path, "w", newline="\n") as f:
        f.write("data;\nparam: E: c :=\n")
        for (u, v), c in kept.items():
            f.write(f"{u} {v} {float(c)!r}\n")
        f.write(";\n")
        f.write("set V := " + " ".join(str(v) for v in inst["Vterm"]) + ";\n")
        f.write("set F := " + " ".join(str(v) for v in inst["F"]) + ";\n")
        f.write("set P := " + " ".join(str(v) for v in inst["P"]) + ";\n")
        f.write(f"param r := {int(inst['r'])};\n")
        f.write(f"param Q := {float(inst['Q'])!r};\n")
        f.write("param w :=\n")
        for v in inst["Vterm"]:
            f.write(f"{v} {float(inst['w'].get(v, 0.0))!r}\n")
        f.write(";\nparam q :=\n")
        for v in inst["P"]:
            f.write(f"{v} {float(inst['q'][v])!r}\n")
        f.write(";\n")


def rebuild_landscape(src, dst, kept, turbines):
    """Write h and s_turbine for the kept cables and turbines, streaming src."""
    want = set(kept)
    h_out, s_out = [], []
    section = None
    with open(src) as f:
        for raw in f:
            line = raw.strip()
            if not line or line == "data;":
                continue
            if line.startswith("param h"):
                section = "h"
                continue
            if line.startswith("param s_turbine"):
                section = "s"
                continue
            if line == ";":
                section = None
                continue
            p = line.split()
            if section == "h":
                u, v = int(p[0]), int(p[1])
                if (u, v) in want:
                    h_out.append((u, v, float(p[2])))
            elif section == "s":
                v = int(p[0])
                if v in turbines:
                    s_out.append((v, float(p[1])))
    with open(dst, "w", newline="\n") as f:
        f.write("data;\nparam h :=\n")
        for u, v, val in h_out:
            f.write(f"{u} {v} {val!r}\n")
        f.write(";\nparam s_turbine :=\n")
        for v, val in s_out:
            f.write(f"{v} {val!r}\n")
        f.write(";\n")
    return len(h_out), len(s_out)


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: python terminals.py <regionA|regionB>")
    region = sys.argv[1]
    src = BASE / "datasets" / region / f"{region}.dat"
    if not src.is_file():
        sys.exit(f"missing instance: {src}")

    t0 = time.perf_counter()
    inst = load_instance(src)
    load_s = time.perf_counter() - t0

    terminals = set(inst["P"]) | set(inst["F"])
    inst["Vterm"] = [v for v in inst["V"] if v in terminals]
    assert inst["r"] in terminals, "root substation must survive"

    t1 = time.perf_counter()
    kept = {}
    for u, v, c in zip(inst["eu"], inst["ev"], inst["ec"]):
        u, v = int(u), int(v)
        if u in terminals and v in terminals:
            kept[(u, v)] = float(c)
    build_s = time.perf_counter() - t1

    tag = f"{region}_term"
    out_dir = BASE / "datasets" / tag
    out_dir.mkdir(parents=True, exist_ok=True)
    write_dat(inst, kept, out_dir / f"{tag}.dat")

    n = len(inst["Vterm"])
    free = sum(1 for c in kept.values() if c <= ZERO)
    print(f"{tag}: {n} points "
          f"({len(inst['P'])} turbine sites + {len(inst['F'])} substations), "
          f"dropped {len(inst['V']) - n} junctions")
    print(f"  cables kept: {len(kept):,} of {len(inst['ec']):,} "
          f"(complete graph on {n} points = {n*(n-1)//2}), "
          f"{free} free grid links")

    t2 = time.perf_counter()
    nh, ns = rebuild_landscape(BASE / "datasets" / region / f"{region}_landscape.dat",
                               out_dir / f"{tag}_landscape.dat", kept, set(inst["P"]))
    land_s = time.perf_counter() - t2
    print(f"  landscape: {nh:,} h entries, {ns} s_turbine entries")
    print(f"  load {load_s:.1f}s | build {build_s:.1f}s | landscape {land_s:.1f}s "
          f"| total {time.perf_counter()-t0:.1f}s")
    print(f"  wrote {out_dir.relative_to(BASE)}/")


if __name__ == "__main__":
    main()
