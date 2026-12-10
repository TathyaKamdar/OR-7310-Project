"""Run GRASP on a blended cost / landscape objective (Part B).

Usage:
    python partb.py --region regionA --seconds 60 --seeds 1,2,3
    python partb.py --region regionA --alphas 1 --seconds 10 --seeds 1

Blended costs, no normalisation: alpha*c[u,v] + (1-alpha)*h[u,v] per cable,
alpha*w[v] + (1-alpha)*s_turbine[v] per turbine; junctions and existing-grid
links are 0 on both scales.
"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import benchmark as B
from benchmark import Inst, grasp, junction_polish

ALPHAS = [0.0, 0.25, 0.5, 0.75, 1.0]
RES = BASE / "results" / "partb"


def load_landscape(region, inst):
    """Load the dense h matrix and per-turbine scenicness, aligned to Inst's indexing."""
    path = BASE / "datasets" / region / f"{region}_landscape.dat"
    n = len(inst.V)
    H = np.zeros((n, n))
    s = np.zeros(inst.nP)
    pidx = {v: k for k, v in enumerate(inst.P)}
    section = None
    seen_h = 0
    with open(path) as f:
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
                a, b = inst.idx[int(p[0])], inst.idx[int(p[1])]
                val = float(p[2])
                H[a, b] = H[b, a] = val
                seen_h += 1
            elif section == "s":
                v = int(p[0])
                if v in pidx:
                    s[pidx[v]] = float(p[1])
    print(f"  landscape: {seen_h:,} h entries, {int((s > 0).sum())} scenic turbines",
          flush=True)
    return H, s


def blend(inst, H, s, alpha):
    """Replace the cost arrays in place with the blended ones."""
    inst.C = alpha * inst.C_orig + (1.0 - alpha) * H
    np.fill_diagonal(inst.C, 0.0)
    inst.w = alpha * inst.w_orig + (1.0 - alpha) * s


def finalise(inst, H, s, alpha, S, sel):
    """Build the plan from the blended MST and score it on the TRUE scales."""
    base = inst.nodes(S, sel)
    _, E = inst.mst(base, edges=True)
    cables = [(inst.V[a], inst.V[b]) for a, b in E]
    pts = {inst.V[i] for i in base}

    cost = {}
    d = inst.d
    for u, v, c in zip(d["eu"], d["ev"], d["ec"]):
        cost[(int(u), int(v))] = cost[(int(v), int(u))] = float(c)
    missing = [e for e in cables if e not in cost]
    assert not missing, f"cable not in the original data: {missing[:3]}"

    C = sum(cost[e] for e in cables) + sum(d["w"][inst.P[t]] for t in S)
    L = (sum(H[inst.idx[u], inst.idx[v]] for u, v in cables)
         + sum(s[t] for t in S))
    obj = alpha * C + (1.0 - alpha) * L

    adj = {x: [] for x in pts}
    for a, b in cables:
        adj[a].append(b)
        adj[b].append(a)
    seen, stack = {d["r"]}, [d["r"]]
    while stack:
        for y in adj[stack.pop()]:
            if y not in seen:
                seen.add(y)
                stack.append(y)
    energy = sum(d["q"][inst.P[t]] for t in S)
    ok = (seen == pts and len(cables) == len(pts) - 1
          and set(inst.F) <= pts and energy >= d["Q"] - 1e-9)
    return ok, C, L, obj, energy, cables, pts, cost


FIELDS = ["region", "alpha", "seed", "budget_s", "C", "L", "objective",
          "energy_GWh", "turbines", "junctions", "points", "cables",
          "search_s", "polish_s", "check", "tag"]


def run_one(inst, H, s, alpha, seed, budget):
    blend(inst, H, s, alpha)
    t0 = time.time()
    T = grasp(inst, budget, seed)
    S = T.S
    search_s = time.time() - t0
    t1 = time.time()
    sel = junction_polish(inst, S)
    polish_s = time.time() - t1
    ok, C, L, obj, energy, cables, pts, cost = finalise(inst, H, s, alpha, S, sel)

    tag = f"{inst.region}_pb_a{str(alpha).replace('.', '')}_s{seed}"
    (RES / "plans").mkdir(parents=True, exist_ok=True)
    with open(RES / "plans" / f"{tag}_nodes.csv", "w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["node_id", "cost_million_EUR"])
        for v in sorted(pts):
            wr.writerow([v, inst.d["w"].get(v, 0.0)])
    with open(RES / "plans" / f"{tag}_edges.csv", "w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["u", "v", "cost_million_EUR"])
        for a, b in cables:
            u, v = (a, b) if a < b else (b, a)
            wr.writerow([u, v, cost[(u, v)]])

    row = dict(region=inst.region, alpha=alpha, seed=seed, budget_s=budget,
               C=round(C, 6), L=round(L, 6), objective=round(obj, 6),
               energy_GWh=round(energy, 3), turbines=len(S), junctions=len(sel),
               points=len(pts), cables=len(cables), search_s=round(search_s, 2),
               polish_s=round(polish_s, 2), check="PASS" if ok else "FAIL", tag=tag)
    RES.mkdir(parents=True, exist_ok=True)
    f = RES / "partb_results.csv"
    new = not f.exists()
    with open(f, "a", newline="") as fh:
        wr = csv.DictWriter(fh, FIELDS)
        if new:
            wr.writeheader()
        wr.writerow(row)
    print(f"{tag:30s} C {C:11.6f} | L {L:11.6f} | obj {obj:11.6f} | "
          f"{len(S)} turbines, {len(sel)} junctions | {search_s:5.1f}s+{polish_s:4.1f}s | "
          f"{row['check']}", flush=True)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    ap.add_argument("--seconds", type=float, default=60)
    ap.add_argument("--seeds", default="1,2,3")
    ap.add_argument("--alphas", default=None)
    a = ap.parse_args()
    alphas = [float(x) for x in a.alphas.split(",")] if a.alphas else ALPHAS
    seeds = [int(x) for x in a.seeds.split(",")]

    inst = Inst(a.region)
    inst.C_orig = inst.C.copy()
    inst.w_orig = inst.w.copy()
    print(f"=== Part B {a.region}: {inst.nP} turbines, {len(inst.J)} junctions",
          flush=True)
    H, s = load_landscape(a.region, inst)

    for alpha in alphas:
        for seed in seeds:
            try:
                run_one(inst, H, s, alpha, seed, a.seconds)
            except Exception as exc:
                print(f"  FAILED alpha={alpha} seed={seed}: {exc}", flush=True)


if __name__ == "__main__":
    main()
