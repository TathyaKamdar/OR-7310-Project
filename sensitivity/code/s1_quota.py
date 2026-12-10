"""S1: cost against quota, sweeping the quota multiplier.

Usage:
    python s1_quota.py --region regionA --seeds 1,2,3 --seconds 60
    python s1_quota.py --region regionB --seeds 1 --seconds 120 --nnls

Region A quota = 70m, Region B quota = 300m. Each level is solved with GRASP
plus the junction polish and verified against the untouched instance file.
m = 1.01/1.03/1.05/1.10 corresponds to designing for yields about 1/3/5/9 per
cent below forecast, since a quota of Q/(1-d) absorbs a drop of d.
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (BASE_COST, BASE_QUOTA, RESULTS, grasp_polish, inst_with_quota,
                    jaccard, knapsack_lb, machine_str, nn_ls, save_plan,
                    verify_on_full_data, write_csv)

MULTIPLIERS = [0.85, 0.90, 0.95, 1.00, 1.01, 1.03, 1.05, 1.10, 1.20]
DESIGN_FOR = {1.01: 1, 1.03: 3, 1.05: 5, 1.10: 9}

COLS = ["region", "multiplier", "quota_GWh", "method", "seed", "budget_s",
        "cost_million_EUR", "turbines", "junctions", "points", "cables",
        "energy_GWh", "energy_margin_pct", "cost_per_GWh",
        "extra_cost_per_extra_GWh", "lower_bound", "gap_pct",
        "jaccard_vs_base", "designs_for_shortfall_pct", "check",
        "full_data_check", "search_s", "polish_s", "machine", "tag"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    ap.add_argument("--seeds", default="1,2,3")
    ap.add_argument("--seconds", type=float, default=60)
    ap.add_argument("--nnls", action="store_true", help="add an nn_ls reference row")
    a = ap.parse_args()
    seeds = [int(s) for s in a.seeds.split(",")]
    region = a.region
    Q0 = BASE_QUOTA[region]

    print(f"S1 {region} | seeds {seeds} | {a.seconds:g}s each | machine {machine_str()}",
          flush=True)

    rows, best_by_m = [], {}
    for m in MULTIPLIERS:
        quota = Q0 * m
        lb = knapsack_lb(region, quota)
        tag_m = f"m{int(round(m * 100)):03d}"

        runs = []
        for seed in seeds:
            I = inst_with_quota(region, quota)
            try:
                r = grasp_polish(I, a.seconds, seed)
            except Exception as exc:
                print(f"  FAILED {region} m={m} seed={seed}: {exc}; retrying once",
                      flush=True)
                try:
                    r = grasp_polish(inst_with_quota(region, quota), a.seconds, seed)
                except Exception as exc2:
                    print(f"  FAILED AGAIN, skipping: {exc2}", flush=True)
                    continue
            runs.append(r)
        if a.nnls:
            try:
                runs.append(nn_ls(inst_with_quota(region, quota)))
            except Exception as exc:
                print(f"  nn_ls failed at m={m}: {exc}", flush=True)

        if not runs:
            continue
        # The best plan at a level is the cheapest over every method tried. On
        # region B the deterministic nn_ls construction beats GRASP, so picking
        # the best GRASP run would carry an inferior plan into S2 and would make
        # the m = 1.00 sanity check fail for the wrong reason.
        best = min(runs, key=lambda r: r["total"])
        best_by_m[m] = best

        for r in runs:
            ok_full, cost_full, energy_full, notes = verify_on_full_data(region, r)
            tag = f"s1_{region}_{tag_m}" + ("" if r is best
                                            else f"_{r['method']}{r['seed']}")
            if r is best:
                save_plan(f"s1_{region}_{tag_m}", r)
            rows.append(dict(
                region=region, multiplier=m, quota_GWh=round(quota, 4),
                method=r["method"], seed=r["seed"], budget_s=r["budget_s"],
                cost_million_EUR=round(r["total"], 6),
                turbines=len(r["turbine_ids"]), junctions=len(r["sel"]),
                points=len(r["pts"]), cables=len(r["cables"]),
                energy_GWh=round(r["energy"], 4),
                energy_margin_pct=round(100 * (r["energy"] - quota) / quota, 4),
                cost_per_GWh=round(r["total"] / r["energy"], 6),
                lower_bound=round(lb, 6),
                gap_pct=round(100 * (r["total"] - lb) / r["total"], 4),
                designs_for_shortfall_pct=DESIGN_FOR.get(m, ""),
                check="PASS" if r["ok"] else "FAIL",
                full_data_check="PASS" if ok_full else "FAIL: " + "; ".join(notes),
                search_s=round(r["search_s"], 2), polish_s=round(r["polish_s"], 2),
                machine="M1", tag=tag))
            print(f"  m={m:<5g} {r['method']:<6s} seed={str(r['seed']):<3s} "
                  f"cost {r['total']:11.6f}  {len(r['turbine_ids'])} turbines  "
                  f"E {r['energy']:8.3f} ({rows[-1]['energy_margin_pct']:+.2f}%)  "
                  f"LB {lb:.4f}  gap {rows[-1]['gap_pct']:.2f}%  "
                  f"{rows[-1]['check']}/{'PASS' if ok_full else 'FAIL'}", flush=True)

    # marginal cost and overlap are computed once every level is known
    base = best_by_m.get(1.00)
    base_set = set(int(t) for t in base["turbine_ids"]) if base else set()
    prev = None
    for m in MULTIPLIERS:
        b = best_by_m.get(m)
        if b is None:
            continue
        for row in rows:
            if row["multiplier"] == m:
                row["jaccard_vs_base"] = round(
                    jaccard(set(int(t) for t in b["turbine_ids"]), base_set), 4)
        if prev is not None:
            dE = b["energy"] - prev["energy"]
            dC = b["total"] - prev["total"]
            val = round(dC / dE, 6) if abs(dE) > 1e-9 else ""
            for row in rows:
                if row["multiplier"] == m and row["method"] == b["method"] \
                        and abs(row["cost_million_EUR"] - round(b["total"], 6)) < 1e-9:
                    row["extra_cost_per_extra_GWh"] = val
        prev = b

    out = RESULTS / f"s1_quota_{region}.csv"
    write_csv(out, COLS, rows)

    sane = best_by_m.get(1.00)
    if sane is not None:
        want = BASE_COST[region]
        delta = abs(sane["total"] - want)
        print(f"  SANITY m=1.00: {sane['total']:.6f} vs expected {want:.6f} -> "
              f"{'MATCH' if delta < 1e-5 else f'DIFFERS by {delta:.2e}'}", flush=True)


if __name__ == "__main__":
    main()
