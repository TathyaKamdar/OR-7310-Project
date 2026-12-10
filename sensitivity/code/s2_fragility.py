"""S2: how much yield shortfall a plan survives before it misses the quota.

Usage:
    python s2_fragility.py              base plans only
    python s2_fragility.py --full       base plans plus the S1 buffer plans
    python s2_fragility.py --full --mc  also the random-yield Monte Carlo

No optimisation: existing plans are re-scored under reduced yields.
"""
import argparse
import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (BASE_QUOTA, PARENT, RESULTS, SENS, load_instance,
                    machine_str, write_csv, write_json)

DROPS = [0.5, 1, 2, 3, 5, 10]
BUFFERS = [1.01, 1.03, 1.05, 1.10]
SIGMAS = [0.03, 0.05]
MC_SAMPLES = 10000
MC_SEED = 20261207


def read_turbines(nodes_csv, turbine_ids):
    """Return the plan's turbine ids from a nodes CSV."""
    out = []
    for r in csv.DictReader(open(nodes_csv, newline="")):
        v = int(r["node_id"])
        if v in turbine_ids:
            out.append(v)
    return out


# The two headline plans: region A 54.949206 (proven optimal) and region B
# 260.014347 (nn_ls plus the junction polish). Named explicitly so S2 can never
# score a different plan that happens to sit in the per-method plans folder.
BASE_PLAN = {"regionA": "regionA_grasp_s1_polished_nodes.csv",
             "regionB": "regionB_nn_ls_polished_nodes.csv"}


def collect_plans(full):
    """Return [(label, region, nodes_csv)] for the base and optional buffer plans."""
    jobs = [("base", r, PARENT / "results" / BASE_PLAN[r])
            for r in ("regionA", "regionB")]
    if full:
        for region in ("regionA", "regionB"):
            for m in BUFFERS:
                p = RESULTS / "plans" / f"s1_{region}_m{int(round(m*100)):03d}_nodes.csv"
                if p.is_file():
                    jobs.append((f"buffer m={m:g}", region, p))
    return [(lab, reg, p) for lab, reg, p in jobs if p.is_file()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--mc", action="store_true")
    a = ap.parse_args()

    print(f"S2 fragility | machine {machine_str()}", flush=True)
    data = {r: load_instance(PARENT / "datasets" / r / f"{r}.dat")
            for r in ("regionA", "regionB")}
    rows, mc_rows = [], []

    for label, region, nodes_csv in collect_plans(a.full):
        d = data[region]
        q = d["q"]
        tset = read_turbines(nodes_csv, set(d["P"]))
        energies = np.array([q[t] for t in tset])
        total = float(energies.sum())
        Q0 = BASE_QUOTA[region]

        for drop in DROPS:
            scaled = total * (1 - drop / 100.0)
            short = Q0 - scaled
            rows.append(dict(
                region=region, plan=label, turbines=len(tset),
                nameplate_energy_GWh=round(total, 4),
                original_quota_GWh=Q0,
                yield_drop_pct=drop,
                energy_after_drop_GWh=round(scaled, 4),
                meets_original_quota="yes" if short <= 1e-9 else "no",
                shortfall_GWh=round(max(short, 0.0), 4),
                spare_GWh=round(max(-short, 0.0), 4),
                machine="M1"))
        # the exact drop at which this plan first misses the quota
        breakeven = (1 - Q0 / total) * 100 if total > 0 else 0.0
        rows[-1]["breakeven_drop_pct"] = round(breakeven, 4)

        if a.mc:
            rng = np.random.default_rng(MC_SEED)
            for sigma in SIGMAS:
                f = rng.normal(1.0, sigma, size=(MC_SAMPLES, len(energies)))
                tot = f @ energies
                p = float((tot >= Q0).mean())
                mc_rows.append(dict(
                    region=region, plan=label, turbines=len(tset),
                    sigma_pct=round(sigma * 100, 1),
                    samples=MC_SAMPLES, seed=MC_SEED,
                    mean_energy_GWh=round(float(tot.mean()), 4),
                    p05_energy_GWh=round(float(np.percentile(tot, 5)), 4),
                    prob_meets_original_quota=round(p, 4),
                    machine="M1"))

    cols = ["region", "plan", "turbines", "nameplate_energy_GWh",
            "original_quota_GWh", "yield_drop_pct", "energy_after_drop_GWh",
            "meets_original_quota", "shortfall_GWh", "spare_GWh",
            "breakeven_drop_pct", "machine"]
    write_csv(RESULTS / "s2_fragility.csv", cols, rows)

    if mc_rows:
        write_csv(RESULTS / "s2_random_yield.csv",
                  ["region", "plan", "turbines", "sigma_pct", "samples", "seed",
                   "mean_energy_GWh", "p05_energy_GWh",
                   "prob_meets_original_quota", "machine"], mc_rows)
        write_json(RESULTS / "s2_random_yield_assumption.json", {
            "model": "each turbine's energy is multiplied by an independent "
                     "Normal(1, sigma) factor; factors are independent across "
                     "turbines and the distribution is not truncated, so a "
                     "factor can exceed 1 or fall below 0",
            "sigmas": SIGMAS, "samples": MC_SAMPLES, "seed": MC_SEED,
            "caveat": "independence across turbines is an assumption, not a "
                      "property of the data; correlated wind years would give "
                      "a wider spread and lower probabilities",
            "machine": machine_str()})

    print(f"  {len(rows)} fragility rows, {len(mc_rows)} Monte Carlo rows", flush=True)


if __name__ == "__main__":
    main()
