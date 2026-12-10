"""An instrumented copy of benchmark.sa(), for the temperature figure only.

benchmark.py is not modified and not called for the search: the loop below is
a copy of its `sa`, with the same parameters (T0 = 2.0, Tend = 0.005), the same
0.70 / 0.15 / 0.15 swap / drop / add move mix, the same geometric cooling on
wall-clock time, and the same acceptance rule. The only additions are the
counters and the periodic log row.

Usage:
    python sa_logged.py --region regionA --seconds 60 --seed 1
    python sa_logged.py --region regionB --seconds 120 --seed 1

A log row is written every LOG_EVERY *evaluated* proposals rather than every
pass of the loop, because a pass that proposes an infeasible move returns
early without costing anything and would otherwise dilute the acceptance
share. The resulting plan gets the junction polish and the full-data check,
exactly as a benchmark run would, but its cost is an illustrative logged run
and is never mixed into the benchmark tables.
"""
import argparse
import csv
import math
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mv_common import DATA, machine_str, verify_on_full_data, write_json

import benchmark as B

LOG_EVERY = 50
COLS = ["evaluated", "seconds", "temperature", "current_cost", "best_cost",
        "worse_proposed_in_window", "worse_accepted_in_window",
        "share_worse_accepted"]


def sa_logged(I, budget, seed, T0=2.0, Tend=0.005):
    """benchmark.sa() with a log row every LOG_EVERY evaluated proposals."""
    rng = np.random.default_rng(seed)
    T = B.Tracker()
    S = B.construct(I, rng, 0.0)
    cur = I.cost(S)
    T.update(S, cur)

    log = []
    evaluated = 0
    worse_prop = worse_acc = 0
    while T.left(budget):
        now = time.time() - T.t0
        temp = T0 * (Tend / T0) ** (now / budget)
        out = [t for t in range(I.nP) if t not in S]
        e = I.energy(S)
        r = rng.random()
        Sl = list(S)
        if r < 0.7 and out:
            a = Sl[rng.integers(len(Sl))]
            b = out[rng.integers(len(out))]
            if e - I.q[a] + I.q[b] < I.Q:
                continue
            N = (S - {a}) | {b}
        elif r < 0.85:
            a = Sl[rng.integers(len(Sl))]
            if e - I.q[a] < I.Q:
                continue
            N = S - {a}
        else:
            if not out:
                continue
            N = S | {out[rng.integers(len(out))]}

        c = I.cost(N)
        evaluated += 1
        is_worse = c > cur
        accept = c <= cur or rng.random() < math.exp(-(c - cur) / temp)
        if is_worse:
            worse_prop += 1
            if accept:
                worse_acc += 1
        if accept:
            S, cur = N, c
            T.update(S, cur)

        if evaluated % LOG_EVERY == 0:
            log.append(dict(
                evaluated=evaluated, seconds=round(now, 3),
                temperature=round(temp, 6), current_cost=round(cur, 6),
                best_cost=round(T.best, 6),
                worse_proposed_in_window=worse_prop,
                worse_accepted_in_window=worse_acc,
                share_worse_accepted=(round(worse_acc / worse_prop, 6)
                                      if worse_prop else "")))
            worse_prop = worse_acc = 0
    return T, log


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    ap.add_argument("--seconds", type=float, required=True)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()

    print(f"SA logged run | {a.region} | {a.seconds:g}s | seed {a.seed} | "
          f"machine {machine_str()}", flush=True)

    I = B.Inst(a.region)
    t0 = time.time()
    T, log = sa_logged(I, a.seconds, a.seed)
    search_s = time.time() - t0

    t1 = time.time()
    sel = B.junction_polish(I, T.S)
    polish_s = time.time() - t1
    ok, total, energy, cables, pts, cost = B.check(I, T.S, sel)
    ok_full, recomputed, energy_full, notes = verify_on_full_data(
        a.region, pts, cables, total)

    DATA.mkdir(parents=True, exist_ok=True)
    out = DATA / f"sa_log_{a.region}.csv"
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, COLS)
        w.writeheader()
        for row in log:
            w.writerow(row)
    print(f"  wrote data/{out.name} ({len(log)} rows)", flush=True)

    write_json(DATA / f"sa_run_{a.region}.json", {
        "note": "illustrative logged run; not part of the benchmark tables",
        "region": a.region, "seed": a.seed, "budget_s": a.seconds,
        "search_seconds": round(search_s, 2), "polish_seconds": round(polish_s, 2),
        "evaluated_proposals": log[-1]["evaluated"] if log else 0,
        "log_every_evaluated": LOG_EVERY,
        "terminals_only_cost": round(T.best, 6),
        "final_cost_after_polish": round(total, 6),
        "turbines": len(T.S), "junctions": len(sel), "points": len(pts),
        "cables": len(cables), "energy_GWh": round(energy, 4),
        "check": "PASS" if ok else "FAIL",
        "full_data_check": "PASS" if ok_full else "FAIL: " + "; ".join(notes),
        "machine": "M1", "machine_detail": machine_str()})

    print(f"  terminals-only {T.best:.6f} -> after polish {total:.6f} "
          f"({len(T.S)} turbines, {len(sel)} junctions)", flush=True)
    print(f"  check {'PASS' if ok else 'FAIL'} / full data "
          f"{'PASS' if ok_full else 'FAIL'}", flush=True)


if __name__ == "__main__":
    main()
