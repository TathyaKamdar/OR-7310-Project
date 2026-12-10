"""Package the upper-bound and Part B results in Peng's deliverable format.

Usage:
    python package_for_peng.py

Reads results/ and datasets/, writes only share_with_peng/ with the _ub suffix.
model_load_seconds is measured here because benchmark.py never recorded it.
"""
import csv
import json
import platform
import re
import shutil
import statistics as st
import subprocess
import sys
import time
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
RES = BASE / "results"
OUT = BASE / "share_with_peng"
OUT_RES = OUT / "results"
OUT_CODE = OUT / "code"

from load_data import load_instance
import check_plan

# --- best upper-bound plans ------------------------------------------------
BEST = {
    "regionA": dict(tag="regionA_grasp_s1", src=RES / "plans", method="grasp",
                    seed=1, budget=60.0),
    "regionB": dict(tag="regionB_grasp_s1", src=RES / "plans", method="grasp",
                    seed=1, budget=300.0),
}

# Best certified lower bounds.
CERTIFIED_LB = {
    "regionA": dict(value=54.94920619450376, name="Gurobi proof",
                    source="full quota_steiner.mod on the full regionA graph, "
                           "3600 s limit, solved in 1435.5 s, gap 0.0000% "
                           "(results/regionA_base3600_summary.json)"),
    "regionB": dict(value=228.944031, name="Peng LB3",
                    source="Peng's lower bound LB3 with MST coefficient "
                           "kappa = 33/65, written beta = 66/130 in his "
                           "weighted summary (the same value; the coefficient "
                           "is named alpha in his lower_bounds.py and renamed "
                           "here so it cannot clash with the Part B alpha), "
                           "machine M2"),
}

ALPHA_TAG = {0.0: "a000", 0.25: "a025", 0.5: "a050", 0.75: "a075", 1.0: "a100"}
PLAN_TAG = {0.0: "a00", 0.25: "a025", 0.5: "a05", 0.75: "a075", 1.0: "a10"}

PENG_KEYS = ["status", "objective_million_EUR", "best_bound", "relative_gap",
             "energy_GWh", "quota_GWh", "selected_vertices", "selected_edges",
             "selected_turbines", "is_tree", "all_fixed_selected",
             "independently_validated", "solve_seconds", "model_load_seconds",
             "time_limit", "threads", "solver_options"]

CODE_FILES = ["load_data.py", "benchmark.py", "check_plan.py", "partb.py",
              "figures.py", "summarize.py", "partb_lower_bounds.py",
              "partb_bounds.py"]


def machine_block(gurobi="13.0.3"):
    cpu = ram = "unknown"
    try:
        ps = ('$c=Get-CimInstance Win32_Processor; $m=Get-CimInstance '
              'Win32_ComputerSystem; "{0}|{1}|{2}|{3}" -f $c.Name.Trim(), '
              '$c.NumberOfCores, $c.NumberOfLogicalProcessors, '
              '[math]::Round($m.TotalPhysicalMemory/1GB,1)')
        o = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                           capture_output=True, text=True, timeout=60).stdout.strip()
        name, cores, logical, gb = o.split("|")
        cpu = f"{name} ({cores} cores / {logical} logical)"
        ram = f"{gb} GB"
    except Exception:
        pass
    return {"cpu": cpu, "ram": ram,
            "os": f"{platform.system()} {platform.release()} {platform.version()}",
            "python": platform.python_version(),
            "gurobi": f"{gurobi} (used for our AMPL runs; the plans shipped here "
                      f"are heuristic and use no solver)"}


def rows(path):
    p = Path(path)
    return list(csv.DictReader(open(p, newline=""))) if p.is_file() else []


def num(x, d=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def write_csv(path, cols, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        for r in data:
            w.writerow({c: r.get(c, "") for c in cols})


def copy_plan(src_dir, tag, dst_stem):
    """Copy a plan's edge and node CSVs into Peng's column names."""
    out = []
    for kind, cols in (("edges", ["u", "v", "cost_million_EUR"]),
                       ("nodes", ["node_id", "cost_million_EUR"])):
        s = src_dir / f"{tag}_{kind}.csv"
        d = OUT_RES / f"{dst_stem}_{kind}.csv"
        data = list(csv.DictReader(open(s, newline="")))
        missing = [c for c in cols if c not in (data[0].keys() if data else cols)]
        if missing:
            sys.exit(f"{s} is missing column(s) {missing}")
        write_csv(d, cols, data)
        out.append(d)
    return out


def verify(tag, src_dir, inst):
    """Re-verify a plan against the FULL data and derive Peng's boolean keys."""
    res = check_plan.check(tag, inst, src_dir)
    probs = " | ".join(res["problems"])
    return dict(
        points=res["points"], cables=res["cables"], turbines=res["turbines"],
        energy=res["energy_GWh"], quota=res["quota_GWh"], C=res["C"], L=res["L"],
        is_tree=(res["cables"] == res["points"] - 1
                 and "reach the root" not in probs),
        all_fixed_selected=("substations missing" not in probs),
        validated=res["passed"], problems=res["problems"])


def gap(obj, bound):
    if bound is None or not obj:
        return None
    g = (obj - bound) / obj
    return 0.0 if -1e-9 < g < 0 else g


# ============================================================ 1 + 2: best plans
def build_best_plans(load_s, mach):
    bench = rows(RES / "bench_results.csv")
    out = {}
    for region, spec in BEST.items():
        inst = load_instance(BASE / "datasets" / region / f"{region}.dat")
        v = verify(spec["tag"], spec["src"], inst)
        row = next(r for r in bench if r["tag"] == spec["tag"])
        search = num(row["search_s"], 0.0)
        polish = num(row["polish_s"], 0.0)
        lb = CERTIFIED_LB[region]
        obj = v["C"]
        rec = {k: None for k in PENG_KEYS}
        rec.update({
            "status": "heuristic",
            "objective_million_EUR": obj,
            "best_bound": lb["value"],
            "relative_gap": gap(obj, lb["value"]),
            "energy_GWh": v["energy"],
            "quota_GWh": v["quota"],
            "selected_vertices": v["points"],
            "selected_edges": v["cables"],
            "selected_turbines": v["turbines"],
            "is_tree": v["is_tree"],
            "all_fixed_selected": v["all_fixed_selected"],
            "independently_validated": v["validated"],
            "solve_seconds": round(search + polish, 4),
            "model_load_seconds": round(load_s[region], 4),
            "time_limit": spec["budget"],
            "threads": None,
            "solver_options": "n/a (heuristic)",
            # --- extra keys ---
            "method": spec["method"],
            "seed": spec["seed"],
            "budget_seconds": spec["budget"],
            "search_seconds": search,
            "polish_seconds": polish,
            "junctions_used": int(row["junctions"]),
            "bound_source": f"{lb['name']}: {lb['source']}",
            "machine": mach,
        })
        p = OUT_RES / f"{region}_ub_summary.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(rec, indent=2))
        copy_plan(spec["src"], spec["tag"], f"{region}_ub")
        out[region] = rec
        print(f"  {region}: {obj:.6f}  validated={v['validated']}  "
              f"gap vs {lb['name']} {100*rec['relative_gap']:.2f}%")
        if v["problems"]:
            print(f"    PROBLEMS: {v['problems']}")
    return out


# ================================================= 2b: compare regionA edges
def compare_regionA():
    ours = RES / "plans" / "regionA_grasp_s1_edges.csv"
    theirs = RES / "regionA_edges.csv"
    print("\n--- comparison with results/regionA_edges.csv ---")
    if not theirs.is_file():
        print("  results/regionA_edges.csv is not present; nothing to compare")
        return None

    def E(p):
        return {tuple(sorted((int(r["u"]), int(r["v"]))))
                for r in csv.DictReader(open(p, newline=""))}
    a, b = E(ours), E(theirs)
    meta = RES / "regionA_summary.json"
    info = json.loads(meta.read_text()) if meta.is_file() else {}
    print(f"  that file: {len(b)} edges, objective "
          f"{info.get('objective_million_EUR')}, status {info.get('status')!r}, "
          f"time_limit {info.get('time_limit')}")
    print(f"  our GRASP plan: {len(a)} edges, objective 54.949206")
    if a == b:
        print("  VERDICT: identical edge sets")
    else:
        print(f"  VERDICT: NOT identical -- only in ours {sorted(a - b)}; "
              f"only in that file {sorted(b - a)}")
    return a == b


# ===================================================== 3: benchmark tables
def build_benchmark():
    data = rows(RES / "bench_results.csv")
    write_csv(OUT_RES / "benchmark_runs_ub.csv", list(data[0].keys()), data)

    groups = {}
    for r in data:
        groups.setdefault((r["region"], r["method"]), []).append(r)
    order = ["nn", "nn_ls", "greedy", "knapsack", "grasp", "sa", "tabu", "memetic"]
    summary = []
    for (region, method), g in sorted(
            groups.items(),
            key=lambda kv: (kv[0][0], order.index(kv[0][1])
                            if kv[0][1] in order else 99)):
        ok = [r for r in g if r["check"] == "PASS"]
        costs = [num(r["final_cost"]) for r in ok if num(r["final_cost"]) is not None]
        times = [num(r["search_s"], 0.0) + num(r["polish_s"], 0.0) for r in g]
        if not costs:
            continue
        summary.append(dict(
            region=region, method=method, runs=len(g), passed=len(ok),
            best=round(min(costs), 6), mean=round(st.mean(costs), 6),
            worst=round(max(costs), 6), spread=round(max(costs) - min(costs), 6),
            mean_seconds=round(st.mean(times), 2),
            best_tag=min(ok, key=lambda r: num(r["final_cost"]))["tag"]))
    write_csv(OUT_RES / "benchmark_summary_ub.csv",
              ["region", "method", "runs", "passed", "best", "mean", "worst",
               "spread", "mean_seconds", "best_tag"], summary)
    print(f"  benchmark_runs_ub.csv ({len(data)} rows), "
          f"benchmark_summary_ub.csv ({len(summary)} rows)")


# ========================================================= 4: Part B
def peng_lb3(region):
    """Peng's weighted LB3 per Part B alpha, from his delivered summary.

    Region B only. The column is LB3 (beta=66/130); beta is the same quantity
    this project calls kappa, and 66/130 is the same value as 33/65. Machine M2.
    """
    f = BASE / "peng" / "results" / f"{region}_weighted_lower_bounds_summary.csv"
    if not f.is_file():
        return {}
    out = {}
    for r in rows(f):
        v = r.get("LB3 (beta=66/130)")
        if v in (None, ""):
            continue
        out[num(r["alpha"])] = (
            num(v), "bound",
            "Peng's LB3 with MST coefficient beta = 66/130 (= kappa = 33/65), "
            "solved on the FULL instance, machine M2 "
            f"(peng/results/{f.name})")
    return out


def knapsack_lower_bound(region):
    """Our blended-knapsack Part B bound, kept as an independent cross-check."""
    script = BASE / "partb_lower_bounds.py"
    if not script.is_file():
        return {}
    try:
        o = subprocess.run([sys.executable, "-X", "utf8", str(script), region],
                           capture_output=True, text=True, timeout=1800)
        if o.returncode != 0:
            print(f"    partb_lower_bounds.py {region} exited {o.returncode}:"
                  f"\n{o.stderr.strip()[:500]}")
            return {}
        out = {}
        for m in re.finditer(r"alpha\s+([0-9.]+)\s*:\s*lower bound\s+([0-9.]+)",
                             o.stdout):
            out[float(m.group(1))] = (
                float(m.group(2)), "bound",
                "partb_lower_bounds.py on the FULL instance: exact knapsack on "
                "turbine cost + each turbine's cheapest incident blended cable, "
                "energies rounded UP (so the bound stays valid)")
        print(f"    partb_lower_bounds.py {region}: "
              + ", ".join(f"a={a:g} {v[0]:.4f}" for a, v in sorted(out.items())))
        return out
    except Exception as exc:
        print(f"    partb_lower_bounds.py failed: {exc}")
        return {}


def partb_lower_bound(region):
    """Return (official, crosscheck) as {alpha: (bound, status, source)}.

    Region A: AMPL on the full graph is the official bound. Region B: Peng's
    LB3 is the official bound; it is far stronger than the knapsack, which is
    kept as an independent cross-check of his numbers.
    """
    cross = knapsack_lower_bound(region)
    if region == "regionA":
        official = {}
        for r in rows(RES / "partb" / "partb_ampl_results.csv"):
            if r["case"] != "regionA":
                continue
            official[num(r["alpha"])] = (num(r["small_model_bound"]), r["status"],
                                         "AMPL quota_steiner_partB.mod on the "
                                         "FULL regionA graph, 300 s")
        return official, cross
    official = peng_lb3(region)
    if not official:
        print(f"    no Peng LB3 summary for {region}; falling back to the "
              f"knapsack bound")
        official = cross
    return official, cross


def build_partb(mach):
    heur = rows(RES / "partb" / "partb_results.csv")
    insts = {r: load_instance(BASE / "datasets" / r / f"{r}.dat")
             for r in ("regionA", "regionB")}
    pairs = {r: partb_lower_bound(r) for r in ("regionA", "regionB")}
    lbs = {r: p[0] for r, p in pairs.items()}
    cross = {r: p[1] for r, p in pairs.items()}

    table = []
    for region in ("regionA", "regionB"):
        for alpha in (0.0, 0.25, 0.5, 0.75, 1.0):
            sel = [r for r in heur if r["region"] == region
                   and abs(num(r["alpha"]) - alpha) < 1e-9
                   and r["check"] == "PASS" and r["seed"] == "1"]
            if not sel:
                continue
            r = sel[0]
            tag = f"{region}_pb_{PLAN_TAG[alpha]}_s1"
            stem = f"partb_{region}_{ALPHA_TAG[alpha]}_ub"
            v = verify(tag, RES / "partb" / "plans", insts[region])
            copy_plan(RES / "partb" / "plans", tag, stem)

            bound, status_raw, src = lbs[region].get(alpha, (None, None, None))
            xbound, _, xsrc = cross[region].get(alpha, (None, None, None))
            obj = num(r["objective"])
            if bound is not None and status_raw == "solved":
                status, bsrc = "proven", src
            elif bound is not None:
                status, bsrc = "heuristic", src
            else:
                status = "heuristic"
                bsrc = ("NOT AVAILABLE - partb_lower_bounds.py is not present "
                        "in the project, so no valid full-model Part B lower "
                        "bound exists for regionB")
            g = gap(obj, bound)

            rec = {k: None for k in PENG_KEYS}
            rec.update({
                "status": status,
                "objective_million_EUR": obj,
                "cost_million_EUR": num(r["C"]),
                "landscape_impact": num(r["L"]),
                "best_bound": bound,
                "relative_gap": g,
                "energy_GWh": v["energy"], "quota_GWh": v["quota"],
                "selected_vertices": v["points"], "selected_edges": v["cables"],
                "selected_turbines": v["turbines"],
                "is_tree": v["is_tree"],
                "all_fixed_selected": v["all_fixed_selected"],
                "independently_validated": v["validated"],
                "solve_seconds": round(num(r["search_s"], 0) + num(r["polish_s"], 0), 4),
                "model_load_seconds": None,
                "time_limit": num(r["budget_s"]),
                "threads": None,
                "solver_options": "n/a (heuristic)",
                "region": region, "alpha": alpha, "seed": 1,
                "junctions_used": int(r["junctions"]),
                "bound_source": bsrc, "machine": mach,
                "crosscheck_bound": round(xbound, 6) if xbound is not None else None,
                "crosscheck_bound_source": xsrc,
            })
            (OUT_RES / f"{stem}_summary.json").write_text(json.dumps(rec, indent=2))

            table.append(dict(
                region=region, alpha=alpha,
                cost_million_EUR=round(num(r["C"]), 6),
                landscape_impact=round(num(r["L"]), 6),
                blended_objective=round(obj, 6),
                turbines=r["turbines"], junctions=r["junctions"],
                status=status,
                lower_bound=round(bound, 6) if bound is not None else "NOT AVAILABLE",
                bound_source=bsrc,
                gap=round(g, 6) if g is not None else "",
                crosscheck_lower_bound=(round(xbound, 6)
                                        if xbound is not None else ""),
                crosscheck_source=xsrc or "",
                plan_files=f"{stem}_edges.csv / {stem}_nodes.csv",
                independently_validated=v["validated"]))

    write_csv(OUT_RES / "partb_summary_ub.csv",
              ["region", "alpha", "cost_million_EUR", "landscape_impact",
               "blended_objective", "turbines", "junctions", "status",
               "lower_bound", "bound_source", "gap",
               "crosscheck_lower_bound", "crosscheck_source", "plan_files",
               "independently_validated"], table)
    nmissing = sum(1 for t in table if t["lower_bound"] == "NOT AVAILABLE")
    print(f"  partb_summary_ub.csv ({len(table)} rows; "
          f"{nmissing} without a valid lower bound)")
    return table


# ================================================ 5: combined bounds
def build_combined(best):
    peng_baseline = {
        "regionA": ("54.949206 (395 s, machine M2); his exported plan is "
                    "node-for-node and edge-for-edge identical to our optimal "
                    "plan, and re-checks PASS on the full data"),
        "regionB": ("826.561598 after 3600 s, bound 0 (machine M2); re-checks "
                    "PASS on the full data, but it is far above our best "
                    "260.014347, so it does not change any upper bound"),
    }
    our_baseline = {
        "regionA": "54.949206 solved, gap 0.0000%, 1435.5 s of a 3600 s limit",
        "regionB": "no solution: Gurobi error 10001 out of memory after ~450 s "
                   "(8 GB laptop, ~90% memory in use at launch)",
    }
    out = []
    for region in ("regionA", "regionB"):
        lb = CERTIFIED_LB[region]
        ub = best[region]["objective_million_EUR"]
        out.append(dict(
            case=region,
            baseline_our_laptop=our_baseline[region],
            baseline_peng_machine=peng_baseline[region],
            our_best_upper_bound=round(ub, 6),
            best_certified_lower_bound=round(lb["value"], 6),
            lower_bound_name=lb["name"],
            lower_bound_source=lb["source"],
            gap=round(gap(ub, lb["value"]), 6)))
    write_csv(OUT_RES / "combined_bounds_ub.csv",
              ["case", "baseline_our_laptop", "baseline_peng_machine",
               "our_best_upper_bound", "best_certified_lower_bound",
               "lower_bound_name", "lower_bound_source", "gap"], out)
    for r in out:
        print(f"  {r['case']}: UB {r['our_best_upper_bound']} vs LB "
              f"{r['best_certified_lower_bound']} ({r['lower_bound_name']}) "
              f"-> gap {100*r['gap']:.2f}%")
    return out


# ================================================ 8 + figures
def build_code_and_figures():
    OUT_CODE.mkdir(parents=True, exist_ok=True)
    copied, missing = [], []
    for f in CODE_FILES:
        s = BASE / f
        if s.is_file():
            shutil.copy2(s, OUT_CODE / f)
            copied.append(f)
        else:
            missing.append(f)
    figs = sorted((RES / "figures").glob("*.png"))
    (OUT_RES / "figures").mkdir(parents=True, exist_ok=True)
    for f in figs:
        shutil.copy2(f, OUT_RES / "figures" / f.name)
    print(f"  code/: {len(copied)} file(s) copied" +
          (f"; MISSING {missing}" if missing else ""))
    print(f"  figures/: {len(figs)} PNG(s)")
    return copied, missing


def make_zip():
    z = BASE / "share_with_peng.zip"
    if z.exists():
        z.unlink()
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(OUT.rglob("*")):
            if p.is_file():
                zf.write(p, p.relative_to(OUT.parent))
    print(f"  {z.name}  ({z.stat().st_size/1024:.0f} KB)")
    return z


if __name__ == "__main__":
    OUT_RES.mkdir(parents=True, exist_ok=True)
    mach = machine_block()

    print("timing the data load (not recorded by benchmark.py) ...")
    import benchmark as B
    load_s = {}
    for region in ("regionA", "regionB"):
        t = time.perf_counter()
        B.Inst(region)
        load_s[region] = time.perf_counter() - t
        print(f"  {region}: {load_s[region]:.2f}s")

    print("\n1 + 2. best plans")
    best = build_best_plans(load_s, mach)
    compare_regionA()
    print("\n3. benchmark tables")
    build_benchmark()
    print("\n4. Part B")
    build_partb(mach)
    print("\n5. combined bounds")
    build_combined(best)
    print("\n8. code and figures")
    build_code_and_figures()
    print("\n9. zip")
    make_zip()
    print("\ndone ->", OUT)
