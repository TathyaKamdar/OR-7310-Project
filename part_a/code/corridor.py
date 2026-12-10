"""Build corridor instances: keep only junctions near the reference plan.

Usage:
    python corridor.py 0.65 1.3 2.6

Junction j is kept when c(u,j) + c(j,v) - c(u,v) <= delta for some reference
cable (u,v); delta is in M EUR. Each instance keeps all terminals, the corridor
junctions, each point's k cheapest cables plus every free grid link (free links
are not charged against k), and every reference-plan cable.
"""
import sys
import time
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from load_data import load_instance

REGION = "regionB"
REF = "regionB_term"          # reference plan
K = 10
ZERO = 1e-12


def read_plan_edges(tag):
    import csv
    with open(BASE / "results" / f"{tag}_edges.csv", newline="") as f:
        return [(int(r["u"]), int(r["v"]), float(r["cost_million_EUR"]))
                for r in csv.DictReader(f)]


def k_cheapest(eu, ev, ec, points, k):
    """Return a mask of kept cables: each point's k cheapest, free links extra."""
    order = np.argsort(ec, kind="stable")
    free = ec <= ZERO
    seen = {v: 0 for v in points}
    keep = free.copy()
    for i in order:
        if free[i]:
            continue
        u, v = int(eu[i]), int(ev[i])
        if seen[u] < k or seen[v] < k:
            keep[i] = True
        seen[u] += 1
        seen[v] += 1
    return keep


def write_dat(path, pts, cables, F, P, r, Q, w, q):
    with open(path, "w", newline="\n") as f:
        f.write("data;\nparam: E: c :=\n")
        for u, v, c in cables:
            f.write(f"{u} {v} {float(c)!r}\n")
        f.write(";\n")
        f.write("set V := " + " ".join(str(v) for v in pts) + ";\n")
        f.write("set F := " + " ".join(str(v) for v in F) + ";\n")
        f.write("set P := " + " ".join(str(v) for v in P) + ";\n")
        f.write(f"param r := {int(r)};\n")
        f.write(f"param Q := {float(Q)!r};\n")
        f.write("param w :=\n")
        for v in pts:
            f.write(f"{v} {float(w.get(v, 0.0))!r}\n")
        f.write(";\nparam q :=\n")
        for v in P:
            f.write(f"{v} {float(q[v])!r}\n")
        f.write(";\n")


def main():
    deltas = [float(a) for a in sys.argv[1:]] or [0.65, 1.3, 2.6]
    t0 = time.perf_counter()
    inst = load_instance(BASE / "datasets" / REGION / f"{REGION}.dat")
    eu, ev, ec = inst["eu"], inst["ev"], inst["ec"]
    V, F, P, w, q, Q, r = (inst["V"], inst["F"], inst["P"], inst["w"],
                           inst["q"], inst["Q"], inst["r"])
    print(f"loaded {len(V)} points, {len(ec):,} cables "
          f"({time.perf_counter()-t0:.1f}s)", flush=True)

    plan = read_plan_edges(REF)
    ends = sorted({u for u, _, _ in plan} | {v for _, v, _ in plan})
    terminals = set(P) | set(F)
    junctions = np.array([v for v in V if v not in terminals])
    print(f"reference plan {REF}: {len(plan)} cables over {len(ends)} points")

    # cable cost from each plan endpoint to every point
    nmax = max(V) + 1
    D = {}
    for t in ends:
        row = np.full(nmax, np.inf)
        m = eu == t
        row[ev[m]] = ec[m]
        m = ev == t
        row[eu[m]] = ec[m]
        row[t] = 0.0
        D[t] = row

    results = []
    for delta in deltas:
        inside = np.zeros(nmax, dtype=bool)
        for u, v, cuv in plan:
            detour = D[u] + D[v] - cuv
            inside |= detour <= delta
        kept_j = junctions[inside[junctions]]
        pts = sorted(terminals | set(int(j) for j in kept_j))

        mask_pt = np.zeros(nmax, dtype=bool)
        mask_pt[pts] = True
        sub = mask_pt[eu] & mask_pt[ev]
        seu, sev, sec = eu[sub], ev[sub], ec[sub]
        keep = k_cheapest(seu, sev, sec, pts, K)
        # force every reference-plan cable to survive
        planset = {(u, v) for u, v, _ in plan} | {(v, u) for u, v, _ in plan}
        for i in range(len(seu)):
            if (int(seu[i]), int(sev[i])) in planset:
                keep[i] = True
        cables = [(int(seu[i]), int(sev[i]), float(sec[i]))
                  for i in np.flatnonzero(keep)]

        tag = f"{REGION}_corr{int(round(delta*100)):03d}"
        out = BASE / "datasets" / tag
        out.mkdir(parents=True, exist_ok=True)
        write_dat(out / f"{tag}.dat", pts, cables, F, P, r, Q, w, q)
        nfree = sum(1 for _, _, c in cables if c <= ZERO)
        print(f"delta={delta:<5} junctions kept {len(kept_j):>5} of {len(junctions)}"
              f" | points {len(pts):>5} | cables {len(cables):>7,}"
              f" (free {nfree}) -> {tag}")
        results.append((delta, len(kept_j), len(pts), len(cables)))

    print(f"\ntotal {time.perf_counter()-t0:.1f}s")


if __name__ == "__main__":
    main()
