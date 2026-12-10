"""S3: how the plan shifts when turbine visibility is weighted more heavily.

Usage:
    python s3_visibility.py --region regionA --budget 57.147174 --seconds 20
    python s3_visibility.py --region regionB --budget 270.414921 --seconds 60 \
        --alphas 0,0.2,0.4,0.6,0.8,1 --resume

Impact with weight k is L_k = sum h*x + k * sum s_turbine*z. For each k the
Part B heuristic is run over a scan of alpha; plans over the cost budget are
discarded and the lowest L_k among the survivors is kept.

Each k is written to its own checkpoint file as soon as it finishes, and the
combined tables are rebuilt from every checkpoint present. With --resume a k
that already has a checkpoint is skipped, so an interrupted scan restarts at
the next k rather than at the beginning.
"""
import argparse
import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (PARENT, RESULTS, jaccard, machine_str, save_plan,
                    verify_on_full_data, write_csv)

import benchmark as B
import partb as PB

KS = [0.5, 1, 2, 3, 5]
KM = 1.3
SUB_FIXED = 2.8

COLS = ["region", "k", "alpha_chosen", "seed", "budget_s", "budget_cost",
        "cost_million_EUR", "L_k", "L_true", "turbines", "junctions",
        "avg_site_scenicness", "total_site_scenicness", "cable_km",
        "avg_cable_scenicness_per_cable", "avg_cable_scenicness_per_km",
        "jaccard_vs_k1", "n_plans_scanned", "n_within_budget",
        "check", "full_data_check", "machine", "turbine_ids"]

SCAN_COLS = ["region", "k", "alpha", "cost_million_EUR", "L_k", "L_true",
             "within_budget", "turbines", "junctions", "check", "machine"]


def ktag(k):
    """Filename-safe form of a weight, so 0.5 becomes 0p5."""
    return f"{k:g}".replace(".", "p")


def cable_km(cables, cost, substations):
    """Convert cable costs to kilometres using the verified cost model."""
    total = 0.0
    for a, b in cables:
        c = cost[(int(a), int(b))]
        if c <= 1e-9:
            continue                      # existing zero-cost grid link
        fixed = SUB_FIXED if (int(a) in substations or int(b) in substations) else 0.0
        total += max(c - fixed, 0.0) / KM
    return total


def read_rows(path):
    return list(csv.DictReader(open(path, newline=""))) if path.is_file() else []


def run_one_k(inst, H, s, substations, k, alphas, a):
    """Scan alpha at this weight, keep the cheapest-impact plan inside budget."""
    s_k = s * k
    pool, scan_rows = [], []
    for alpha in alphas:
        for attempt in (1, 2):
            try:
                PB.blend(inst, H, s_k, alpha)
                T = B.grasp(inst, a.seconds, a.seed)
                sel = B.junction_polish(inst, T.S)
                ok, C, L_k, obj, energy, cables, pts, cost = PB.finalise(
                    inst, H, s_k, alpha, T.S, sel)
                break
            except Exception as exc:
                print(f"  FAILED k={k} alpha={alpha} (attempt {attempt}): {exc}",
                      flush=True)
                if attempt == 2:
                    ok = None
        if ok is None:
            continue
        L_true = (sum(H[inst.idx[u], inst.idx[v]] for u, v in cables)
                  + sum(float(s[t]) for t in T.S))
        pool.append(dict(k=k, alpha=alpha, C=C, L_k=L_k, L_true=L_true, ok=ok,
                         S=T.S, sel=sel, cables=cables, pts=pts, cost=cost,
                         energy=energy,
                         turbine_ids=[int(inst.P[t]) for t in T.S]))
        inside = C <= a.budget + 1e-9
        scan_rows.append(dict(region=a.region, k=k, alpha=alpha,
                              cost_million_EUR=round(C, 6),
                              L_k=round(L_k, 6), L_true=round(L_true, 6),
                              within_budget="yes" if inside else "no",
                              turbines=len(T.S), junctions=len(sel),
                              check="PASS" if ok else "FAIL", machine="M1"))
        print(f"    k={k:<4g} alpha={alpha:<4g} C {C:11.6f} "
              f"L_k {L_k:11.6f} L {L_true:11.6f} "
              f"{'in' if inside else 'OVER'} budget", flush=True)

    feasible = [r for r in pool if r["ok"] and r["C"] <= a.budget + 1e-9]
    if not feasible:
        print(f"  k={k}: no plan within budget", flush=True)
        return None, scan_rows

    best = min(feasible, key=lambda r: r["L_k"])
    res = dict(cables=best["cables"], pts=best["pts"], cost=best["cost"],
               total=best["C"])
    ok_full, cost_full, energy_full, notes = verify_on_full_data(a.region, res)
    save_plan(f"s3_{a.region}_k{ktag(k)}", res)

    sites = [float(s[t]) for t in best["S"]]
    km = cable_km(best["cables"], best["cost"], substations)
    hsum = sum(H[inst.idx[u], inst.idx[v]] for u, v in best["cables"])
    row = dict(
        region=a.region, k=k, alpha_chosen=best["alpha"], seed=a.seed,
        budget_s=a.seconds, budget_cost=round(a.budget, 6),
        cost_million_EUR=round(best["C"], 6), L_k=round(best["L_k"], 6),
        L_true=round(best["L_true"], 6), turbines=len(best["S"]),
        junctions=len(best["sel"]),
        avg_site_scenicness=round(float(np.mean(sites)), 6) if sites else "",
        total_site_scenicness=round(float(np.sum(sites)), 6),
        cable_km=round(km, 4),
        avg_cable_scenicness_per_cable=round(hsum / len(best["cables"]), 6),
        avg_cable_scenicness_per_km=round(hsum / km, 6) if km > 1e-9 else "",
        jaccard_vs_k1="", n_plans_scanned=len(pool), n_within_budget=len(feasible),
        check="PASS" if best["ok"] else "FAIL",
        full_data_check="PASS" if ok_full else "FAIL: " + "; ".join(notes),
        machine="M1",
        turbine_ids=" ".join(str(t) for t in sorted(best["turbine_ids"])))
    return row, scan_rows


def merge(region):
    """Rebuild the combined tables from every per-k checkpoint on disk."""
    ck = sorted(RESULTS.glob(f"s3_visibility_{region}_k*.csv"))
    rows = [r for p in ck for r in read_rows(p)]
    if not rows:
        return None
    rows.sort(key=lambda r: float(r["k"]))

    k1 = next((r for r in rows if abs(float(r["k"]) - 1.0) < 1e-9), None)
    base = set(k1["turbine_ids"].split()) if k1 else set()
    for r in rows:
        r["jaccard_vs_k1"] = (round(jaccard(r["turbine_ids"].split(), base), 4)
                              if base else "")
    write_csv(RESULTS / f"s3_visibility_{region}.csv", COLS, rows)

    scans = [r for p in sorted(RESULTS.glob(f"s3_alpha_scan_{region}_k*.csv"))
             for r in read_rows(p)]
    scans.sort(key=lambda r: (float(r["k"]), float(r["alpha"])))
    write_csv(RESULTS / f"s3_alpha_scan_{region}.csv", SCAN_COLS, scans)
    return k1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    ap.add_argument("--budget", type=float, required=True)
    ap.add_argument("--seconds", type=float, default=20)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--alphas", default=",".join(f"{x / 10:g}" for x in range(11)))
    ap.add_argument("--ks", default=",".join(f"{k:g}" for k in KS))
    ap.add_argument("--resume", action="store_true",
                    help="skip any k that already has a checkpoint file")
    a = ap.parse_args()
    alphas = [float(x) for x in a.alphas.split(",")]
    ks = [float(x) for x in a.ks.split(",")]

    print(f"S3 {a.region} | budget C <= {a.budget:.6f} | k {ks} | alphas {alphas} | "
          f"{a.seconds:g}s each | seed {a.seed} | machine {machine_str()}", flush=True)

    todo = []
    for k in ks:
        ckpt = RESULTS / f"s3_visibility_{a.region}_k{ktag(k)}.csv"
        if a.resume and ckpt.is_file():
            print(f"  k={k:g} already done, skipping", flush=True)
        else:
            todo.append(k)

    if todo:
        inst = B.Inst(a.region)
        inst.C_orig = inst.C.copy()
        inst.w_orig = inst.w.copy()
        H, s = PB.load_landscape(a.region, inst)
        substations = set(int(f) for f in inst.F)

        for k in todo:
            row, scan_rows = run_one_k(inst, H, s, substations, k, alphas, a)
            if scan_rows:
                write_csv(RESULTS / f"s3_alpha_scan_{a.region}_k{ktag(k)}.csv",
                          SCAN_COLS, scan_rows)
            if row:
                write_csv(RESULTS / f"s3_visibility_{a.region}_k{ktag(k)}.csv",
                          COLS, [row])

    k1 = merge(a.region)
    if k1 is not None:
        print(f"  SANITY k=1: C {float(k1['cost_million_EUR']):.6f}, "
              f"L {float(k1['L_true']):.6f} "
              f"(known knee plan C 57.137887, L 114.591261)", flush=True)


if __name__ == "__main__":
    main()
