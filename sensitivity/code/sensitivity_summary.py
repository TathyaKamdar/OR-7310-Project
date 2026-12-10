"""Job 1(b): compact summary of the sensitivity results that are already on disk.

Nothing is re-run and nothing in sensitivity/ is written to. The three studies
are read from sensitivity/results/ and re-tabulated to 6 decimals, with the
machine each was produced on. Three CSVs are written under results/.

S1 note: every multiplier was solved several times (3 GRASP seeds on Region A,
GRASP + NN-LS on Region B). The seeds agree exactly on Region A; on Region B
GRASP wins at every multiplier. The table keeps the best plan per multiplier and
records how many runs backed it.

Usage:  python sensitivity_summary.py
"""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
SENS = HERE / "sensitivity" / "results"
OUT = HERE / "results"


def rd(name):
    with open(SENS / name, newline="") as f:
        return list(csv.DictReader(f))


def num(x):
    return float(x) if x not in ("", None) else None


def f6(x):
    return "" if x is None else f"{x:.6f}"


def write(name, rows):
    p = OUT / name
    with open(p, "w", newline="") as f:
        wr = csv.DictWriter(f, list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)
    print(f"\n  -> wrote results/{name}")


def s1():
    print("\n" + "=" * 108)
    print("S1  QUOTA SWEEP - what a change in the required energy does to the cost")
    print("=" * 108)
    out = []
    for region in ("regionA", "regionB"):
        rows = rd(f"s1_quota_{region}.csv")
        by = {}
        for r in rows:
            m = num(r["multiplier"])
            if m not in by or num(r["cost_million_EUR"]) < num(by[m]["cost_million_EUR"]):
                by[m] = r
            by[m].setdefault("_n", 0)
        counts = {}
        for r in rows:
            counts[num(r["multiplier"])] = counts.get(num(r["multiplier"]), 0) + 1
        base = num(by[1.0]["cost_million_EUR"])
        print(f"\n{region}   (machine {by[1.0]['machine']}, m = 1 cost {base:.6f} M EUR)")
        print(f"  {'m':>5} {'quota GWh':>11} {'cost M EUR':>13} {'% vs m=1':>10} {'turb':>5} "
              f"{'energy GWh':>12} {'margin %':>9} {'Jaccard':>8} {'runs':>5} {'check':>6}")
        for m in sorted(by):
            r = by[m]
            c = num(r["cost_million_EUR"])
            pct = 100 * (c - base) / base
            print(f"  {m:>5} {num(r['quota_GWh']):>11.6f} {c:>13.6f} {pct:>+10.4f} "
                  f"{int(r['turbines']):>5} {num(r['energy_GWh']):>12.6f} "
                  f"{num(r['energy_margin_pct']):>9.4f} {num(r['jaccard_vs_base']):>8.4f} "
                  f"{counts[m]:>5} {r['full_data_check']:>6}")
            out.append(dict(region=region, multiplier=m, quota_GWh=f6(num(r["quota_GWh"])),
                            cost_million_EUR=f6(c), pct_change_vs_m1=f"{pct:.6f}",
                            turbines=r["turbines"], energy_GWh=f6(num(r["energy_GWh"])),
                            energy_margin_pct=f6(num(r["energy_margin_pct"])),
                            jaccard_vs_m1=f6(num(r["jaccard_vs_base"])),
                            runs_at_this_multiplier=counts[m], method=r["method"],
                            full_data_check=r["full_data_check"], machine=r["machine"]))
    write("sensitivity_summary_s1.csv", out)


def s2():
    print("\n" + "=" * 108)
    print("S2  MONTE CARLO - will the plan still meet the ORIGINAL quota if yields come in low?")
    print("=" * 108)
    ry = rd("s2_random_yield.csv")
    fr = rd("s2_fragility.csv")
    be = {}
    for r in fr:
        if r["breakeven_drop_pct"]:
            be[(r["region"], r["plan"])] = num(r["breakeven_drop_pct"])
    sigmas = sorted({num(r["sigma_pct"]) for r in ry})
    out = []
    for region in ("regionA", "regionB"):
        rows = [r for r in ry if r["region"] == region]
        print(f"\n{region}   (machine {rows[0]['machine']}, {int(rows[0]['samples']):,} samples, "
              f"seed {rows[0]['seed']})")
        head = "  ".join(f"P(meet quota) sigma={s:g}%" for s in sigmas)
        print(f"  {'plan':<16} {'turb':>5} {'nameplate GWh':>14} {head}   {'breakeven drop %':>17}")
        plans = []
        for r in rows:
            if r["plan"] not in plans:
                plans.append(r["plan"])
        for plan in plans:
            pr = {num(r["sigma_pct"]): num(r["prob_meets_original_quota"]) for r in rows if r["plan"] == plan}
            mean = {num(r["sigma_pct"]): num(r["mean_energy_GWh"]) for r in rows if r["plan"] == plan}
            one = next(r for r in rows if r["plan"] == plan)
            b = be.get((region, plan))
            cells = "".join(f"{pr[s]:>22.6f}" for s in sigmas)
            print(f"  {plan:<16} {int(one['turbines']):>5} {list(mean.values())[0]:>14.6f}{cells}"
                  f"{('' if b is None else f'{b:.4f}'):>18}")
            row = dict(region=region, plan=plan, turbines=one["turbines"],
                       mean_energy_GWh=f6(list(mean.values())[0]))
            for s in sigmas:
                row[f"prob_meets_original_quota_sigma_{s:g}pct"] = f6(pr[s])
            row["breakeven_yield_drop_pct"] = f6(b)
            row["samples"] = one["samples"]
            row["seed"] = one["seed"]
            row["machine"] = one["machine"]
            out.append(row)
    print("\n  breakeven drop % = the uniform yield shortfall at which the plan stops meeting the")
    print("  original quota. Plans not sampled by the Monte Carlo still have a breakeven value:")
    for (region, plan), b in sorted(be.items()):
        if not any(r["region"] == region and r["plan"] == plan for r in ry):
            print(f"    {region:<9} {plan:<16} breakeven {b:.4f}%")
            out.append(dict(region=region, plan=plan, turbines="", mean_energy_GWh="",
                            **{f"prob_meets_original_quota_sigma_{s:g}pct": "" for s in sigmas},
                            breakeven_yield_drop_pct=f6(b), samples="", seed="",
                            machine="M1"))
    write("sensitivity_summary_s2.csv", out)


def s3():
    print("\n" + "=" * 108)
    print("S3  VISIBILITY WEIGHT - does the chosen plan survive a change in how scenicness is weighted?")
    print("=" * 108)
    out = []
    for region in ("regionA", "regionB"):
        rows = sorted(rd(f"s3_visibility_{region}.csv"), key=lambda r: num(r["k"]))
        print(f"\n{region}   (machine {rows[0]['machine']}, budget {num(rows[0]['budget_cost']):.6f} M EUR)")
        print(f"  {'k':>5} {'alpha':>7} {'C (cost)':>13} {'L true (k=1)':>14} {'L_k weighted':>14} "
              f"{'turb':>5} {'junc':>5} {'cable km':>10} {'Jaccard vs k=1':>15} {'check':>6}")
        for r in rows:
            jac = num(r["jaccard_vs_k1"])
            print(f"  {num(r['k']):>5g} {num(r['alpha_chosen']):>7.2f} {num(r['cost_million_EUR']):>13.6f} "
                  f"{num(r['L_true']):>14.6f} {num(r['L_k']):>14.6f} {int(r['turbines']):>5} "
                  f"{int(r['junctions']):>5} {num(r['cable_km']):>10.6f} "
                  f"{(1.0 if jac is None else jac):>15.6f} {r['full_data_check']:>6}")
            out.append(dict(region=region, k=num(r["k"]), alpha_chosen=num(r["alpha_chosen"]),
                            cost_million_EUR=f6(num(r["cost_million_EUR"])),
                            L_true_at_k1=f6(num(r["L_true"])), L_k_weighted=f6(num(r["L_k"])),
                            turbines=r["turbines"], junctions=r["junctions"],
                            cable_km=f6(num(r["cable_km"])),
                            jaccard_vs_k1=f6(1.0 if jac is None else jac),
                            budget_cost=f6(num(r["budget_cost"])),
                            full_data_check=r["full_data_check"], machine=r["machine"]))
    write("sensitivity_summary_s3.csv", out)


FIGURES = [
    ("sensitivity/figures/s1_cost_vs_quota.png",
     "S1: cost against the quota multiplier for both regions - the cost of buying energy headroom."),
    ("sensitivity/figures/s2_fragility.png",
     "S2: energy left after a uniform yield drop, against the drop size, with the original quota marked."),
    ("sensitivity/figures/s2_random_yield.png",
     "S2: distribution of delivered energy under random per-turbine yields, per plan and sigma."),
    ("sensitivity/figures/s3_stability_regionA.png",
     "S3: Region A - how the chosen plan and its cost/impact move as the visibility weight k changes."),
    ("sensitivity/figures/s3_stability_regionB.png",
     "S3: Region B - the same visibility-weight scan."),
]


def figures():
    print("\n" + "=" * 108)
    print("SENSITIVITY FIGURES ON DISK")
    print("=" * 108)
    for rel, what in FIGURES:
        mark = "" if (HERE / rel).is_file() else "   [MISSING]"
        print(f"  {rel}{mark}\n      {what}")


if __name__ == "__main__":
    s1(); s2(); s3(); figures()
