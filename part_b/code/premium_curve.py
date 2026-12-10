"""Job 4: the cost-premium curve for Region A.

For each premium p, minimise the landscape impact L subject to every original
constraint plus a budget of (1+p) times the proven cost optimum, using the model
copy quota_steiner_budget.mod. Sweeping p answers "what does a given percentage
of extra spend buy in landscape terms?" directly, and unlike the weighted sum it
can reach points on a non-convex frontier.

Each run is warm-started from the best plan already known that fits its budget,
meaning the lowest-impact plan whose cost is within the budget. Every plan is
exported and re-verified with check_plan.py against the full original data.

Usage:  python premium_curve.py [--time 450] [--premiums 1,2,3,4,5,7,10]
"""
import argparse
import csv
import json
import subprocess
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
CASE = "regionA"
OPTIMUM = 54.949206          # proven cost optimum for Region A

# Plans already on disk, as (tag, C, L). The warm start for a budget is the
# lowest-L plan among those that fit it.
KNOWN = [
    ("regionA_pb10", 54.949206, 132.254227, 1.0),
    ("regionA_pb075", 57.137887, 114.591261, 0.75),
    ("regionA_pb05", 57.767148, 113.894700, 0.5),
    ("regionA_pb025", 59.956840, 112.214367, 0.25),
    ("regionA_pb00", 59.956838, 112.214364, 0.0),
]
BASE_L = 132.254229           # impact of the cost-optimal plan, the zero of the curve.
# Recomputed by check_plan.py from regionA_pb10, not read from its solver
# summary, which reports 132.254227. Every other C and L on this curve comes
# from check_plan.py, so the baseline has to as well or the percentages are
# measured against a different ruler than the points.


def warm_for(budget):
    fits = [k for k in KNOWN if k[1] <= budget + 1e-9]
    return min(fits, key=lambda k: k[2]) if fits else None


def load_plan(tag):
    with open(BASE / "results" / f"{tag}_nodes.csv", newline="") as fh:
        nodes = [int(r["node_id"]) for r in csv.DictReader(fh)]
    with open(BASE / "results" / f"{tag}_edges.csv", newline="") as fh:
        edges = [(int(r["u"]), int(r["v"])) for r in csv.DictReader(fh)]
    return nodes, edges


def solve_one(p, tlim):
    from amplpy import AMPL
    budget = (1 + p / 100.0) * OPTIMUM
    warm = warm_for(budget)
    ampl = AMPL()
    t0 = time.perf_counter()
    ampl.read(str(BASE / "quota_steiner_budget.mod"))
    ampl.read_data(str(BASE / "datasets" / CASE / f"{CASE}.dat"))
    ampl.read_data(str(BASE / "datasets" / CASE / f"{CASE}_landscape.dat"))
    ampl.param["budget"] = budget
    load_s = time.perf_counter() - t0

    if warm:
        wn, we = load_plan(warm[0])
        ampl.eval("param xstart {E} default 0; param zstart {V} default 0;")
        ampl.get_parameter("zstart").set_values({v: 1 for v in wn})
        present = {(int(u), int(v)) for u, v in ampl.get_set("E").get_values().to_list()}
        for u, v in we:
            key = (u, v) if (u, v) in present else ((v, u) if (v, u) in present else None)
            if key:
                ampl.get_parameter("xstart").set_values({key: 1})
        ampl.eval("let {v in V} z[v] := zstart[v];")
        ampl.eval("let {(u,v) in E} x[u,v] := xstart[u,v];")

    options = ["mip:bestbound=1", "mipgap=0", "outlev=1", f"timelim={tlim}", "mip:start=1"]
    ampl.option["solver"] = "gurobi"
    ampl.option["gurobi_options"] = " ".join(options)
    t1 = time.perf_counter()
    ampl.solve()
    solve_s = time.perf_counter() - t1

    status = ampl.get_value("solve_result")
    L = float(ampl.get_objective("Impact").value())
    bound = float(ampl.get_value("Impact.bestbound"))
    gap = abs(L - bound) / abs(L) if L else 0.0
    C = float(ampl.get_value("sum {(u,v) in E} c[u,v]*x[u,v] + sum {v in V} w[v]*z[v]"))
    energy = float(ampl.get_value("sum {v in P} q[v]*z[v]"))
    nturb = int(ampl.get_value("sum {v in P} z[v]"))

    tag = f"{CASE}_prem{str(p).replace('.', 'p')}"
    out = BASE / "results"
    edges = ampl.get_data("{(u,v) in E: x[u,v] > 0.5} c[u,v]").to_pandas()
    nodes = ampl.get_data("{v in V: z[v] > 0.5} w[v]").to_pandas()
    edges.index.names = ["u", "v"]; edges.columns = ["cost_million_EUR"]
    nodes.index.name = "node_id"; nodes.columns = ["cost_million_EUR"]
    edges.to_csv(out / f"{tag}_edges.csv")
    nodes.to_csv(out / f"{tag}_nodes.csv")
    ampl.close()

    row = dict(case=CASE, premium_pct=p, budget=round(budget, 6),
               C_solver=round(C, 6), L_solver=round(L, 6),
               best_bound_L=round(bound, 6), gap_pct=round(100 * gap, 6),
               proven="yes" if gap <= 1e-9 else "no", status=status,
               turbines=nturb, points=len(nodes), cables=len(edges),
               energy_GWh=round(energy, 6), warm_start=warm[0] if warm else "",
               solve_seconds=round(solve_s, 2), model_load_seconds=round(load_s, 2),
               time_limit=tlim, machine="M1", tag=tag)
    print(f"  p={p:>4}%  budget {budget:9.6f}  C {C:9.6f}  L {L:10.6f}  bound {bound:10.6f}  "
          f"gap {100*gap:7.4f}%  {status:<9} {solve_s:6.1f}s  warm {warm[0] if warm else '-'}",
          flush=True)
    return row


CHECK_RE = None


def finalise(rows):
    """Replace the solver's C and L with values recomputed from the exported plans.

    The solver's objective readout carries numerical tolerance: the p = 2% and
    p = 3% runs produced byte-identical plan files yet reported L as 130.190317
    and 130.190303. Identical plans cannot have different impact, so those
    digits are noise. check_plan.py recomputes both quantities from the plan
    against the full original data, and that is what the curve is built from.
    """
    import re
    tags = [r["tag"] for r in rows]
    print("\n  verifying every plan with check_plan.py on the FULL original data ...", flush=True)
    cp = subprocess.run([sys.executable, str(BASE / "check_plan.py"), *tags],
                        capture_output=True, text=True, cwd=str(BASE))
    seen, cur = {}, None
    for line in cp.stdout.splitlines():
        if line.startswith("--- "):
            cur = line.split()[1]
            seen[cur] = {}
        elif cur:
            m = re.search(r"C \(cost\)\s*=\s*([0-9.]+)", line)
            if m:
                seen[cur]["C"] = float(m.group(1))
            m = re.search(r"L \(landscape\)\s*=\s*([0-9.]+)", line)
            if m:
                seen[cur]["L"] = float(m.group(1))
            if "VERDICT:" in line:
                seen[cur]["check"] = "PASS" if "PASS" in line else "FAIL"
    npass = sum(1 for v in seen.values() if v.get("check") == "PASS")
    print(f"  check_plan.py: {npass} PASS, {len(tags) - npass} not PASS, of {len(tags)}")

    for r in rows:
        v = seen.get(r["tag"], {})
        if "C" not in v or "L" not in v:
            raise SystemExit(f"check_plan.py returned no C/L for {r['tag']}")
        r["C"], r["L"] = round(v["C"], 6), round(v["L"], 6)
        r["full_data_check"] = v.get("check", "NOT CHECKED")
        r["extra_cost_pct"] = round(100 * (v["C"] - OPTIMUM) / OPTIMUM, 6)
        r["impact_removed_pct"] = round(100 * (BASE_L - v["L"]) / BASE_L, 6)
        dC, dL = abs(v["C"] - r["C_solver"]), abs(v["L"] - r["L_solver"])
        r["solver_readout_drift"] = f"C {dC:.2e}, L {dL:.2e}"
        # A proven run's bound is a bound on the TRUE impact, so it must not
        # exceed the recomputed impact by more than the same tolerance.
        if r["proven"] == "yes" and r["best_bound_L"] > v["L"] + 1e-4:
            raise SystemExit(f"{r['tag']}: proven bound {r['best_bound_L']} exceeds recomputed L {v['L']}")

    Ls = [r["L"] for r in rows]
    assert all(Ls[i] >= Ls[i + 1] - 1e-9 for i in range(len(Ls) - 1)), \
        "a looser budget produced a worse impact; the sweep is inconsistent"
    return rows


def figure(rows):
    """The cost-premium curve.

    An unproven run is not a point on the frontier: its plan is an upper bound on
    the impact, and its best bound is a lower one, so the true optimum for that
    budget lies somewhere between. Drawing those runs as plain dots would claim
    four answers the solver never established - at p = 3% the achieved plan
    removes 1.6% of the impact while the bound allows anything up to 23.1%. Each
    unproven run therefore carries a bar spanning its own range.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    SURFACE, INK, MUTED, GRID = "#fcfcfb", "#0b0b0b", "#a8a7a1", "#e6e5e1"
    BLUE, ORANGE = "#2a78d6", "#eb6834"
    plt.rcParams.update({
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "axes.edgecolor": MUTED, "axes.labelcolor": INK, "text.color": INK,
        "xtick.color": "#52514e", "ytick.color": "#52514e", "grid.color": GRID,
        "font.size": 10, "axes.titlesize": 12,
        "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(9.6, 6.0))

    def removed(L):
        return 100 * (BASE_L - L) / BASE_L

    # the weighted-sum plans, drawn large and underneath so a coincidence shows
    # as an orange ring around a blue dot rather than hiding one of the two
    for tag, C, L, al in KNOWN:
        if al == 1.0:
            continue
        ax.plot(100 * (C - OPTIMUM) / OPTIMUM, removed(L), "D", ms=13, mfc="none",
                mec=ORANGE, mew=2.2, zorder=4)

    ax.plot([r["extra_cost_pct"] for r in rows], [r["impact_removed_pct"] for r in rows],
            "-", color=BLUE, lw=1.7, zorder=3, alpha=0.75)

    for r in rows:
        x, y = r["extra_cost_pct"], r["impact_removed_pct"]
        if r["proven"] != "yes":
            top = removed(r["best_bound_L"])
            ax.plot([x, x], [y, top], "-", color=BLUE, lw=1.4, alpha=0.45, zorder=4)
            ax.plot([x - 0.055, x + 0.055], [top, top], "-", color=BLUE, lw=1.4,
                    alpha=0.45, zorder=4)
        ax.plot(x, y, "o", ms=8.5, mfc=BLUE if r["proven"] == "yes" else SURFACE,
                mec=BLUE, mew=2.0, zorder=6)

    # one label per distinct point, so the three identical tight-budget runs do
    # not print three labels on top of each other
    groups = {}
    for r in rows:
        groups.setdefault((round(r["extra_cost_pct"], 4), round(r["impact_removed_pct"], 4)),
                          []).append(r["premium_pct"])
    # neighbouring points sit close together on x, so alternate the labels above
    # and below the markers rather than letting them overprint each other
    for i, ((x, y), ps) in enumerate(sorted(groups.items())):
        txt = "p = " + ", ".join(f"{p:g}" for p in ps) + "%"
        dy, va = ((-13, "top") if i % 2 == 0 else (12, "bottom"))
        ax.annotate(txt, (x, y), textcoords="offset points", xytext=(9, dy),
                    ha="left", va=va, fontsize=9, color="#52514e", zorder=7)

    ax.plot([], [], "D", ms=11, mfc="none", mec=ORANGE, mew=2.2,
            label="weighted-sum plan (alpha = 0, 0.25, 0.5, 0.75)")
    ax.plot([], [], "o", ms=8.5, mfc=BLUE, mec=BLUE, mew=2.0, label="budget run, proven optimal")
    ax.plot([], [], "o", ms=8.5, mfc=SURFACE, mec=BLUE, mew=2.0,
            label="budget run, 450 s limit reached")
    ax.plot([], [], "-", color=BLUE, lw=1.4, alpha=0.45,
            label="where the true optimum could still lie, up to the solver's bound")

    ax.set_xlabel("extra cost actually spent, above the proven optimum of 54.949206 M EUR  (%)")
    ax.set_ylabel("landscape impact removed, against the cost-optimal plan  (%)")
    ax.set_title("Region A: the first 4% of extra spend removes 13.4% of the landscape impact;\n"
                 "the next 5% removes only 1.8 more - but four of the seven budgets were never proven",
                 loc="left", pad=12)
    ax.grid(True, lw=0.6, alpha=0.65)
    ax.set_axisbelow(True)
    ax.set_ylim(0, max(removed(r["best_bound_L"]) for r in rows) + 2.0)
    ax.legend(frameon=False, loc="lower right", fontsize=9)
    fig.tight_layout()
    p = BASE / "results" / "figures" / "premium_curve_regionA.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(p, dpi=200)
    plt.close(fig)
    print(f"  wrote results/figures/{p.name}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--time", type=float, default=450)
    ap.add_argument("--premiums", default="1,2,3,4,5,7,10")
    ap.add_argument("--rebuild", action="store_true",
                    help="re-derive the table and figure from the plans already on "
                         "disk, without running the solver again")
    a = ap.parse_args()
    out = BASE / "results" / "partb"
    out.mkdir(parents=True, exist_ok=True)
    raw = out / "premium_curve_runs.json"

    if a.rebuild:
        rows = json.loads(raw.read_text())
        print(f"  rebuilding from {raw.relative_to(BASE)} - no solver run")
    else:
        ps = [float(s) if "." in s else int(s) for s in a.premiums.split(",")]
        rows = [solve_one(p, a.time) for p in ps]
        raw.write_text(json.dumps(rows, indent=2))

    rows = finalise(rows)
    with open(out / "premium_curve.csv", "w", newline="") as fh:
        wr = csv.DictWriter(fh, list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)
    print("  wrote results/partb/premium_curve.csv")
    figure(rows)


if __name__ == "__main__":
    main()
