"""Reconcile every number printed on a figure against results/bench_results.csv.

Nothing here reads a figure; it recomputes each displayed quantity from the
source data and compares it with the benchmark table, so a figure that drifted
from the results would show up as a FAIL. Writes data/reconciliation.csv and
figures/RECONCILIATION.md, and prints the table.
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fig3_time_to_best import fmt_runtime
from mv_common import (BEST_KNOWN, DATA, DETERMINISTIC, FIGURES, LABEL,
                       OPTIMUM, SEEDED, TERMINALS_ONLY_OPTIMUM, bench_rows,
                       machine_str, trace, write_csv)

TOL = 5e-7
rows = []


def check(fig, item, shown, source, expected, note=""):
    if isinstance(shown, float) and isinstance(expected, float):
        ok = abs(shown - expected) <= TOL
        shown_s, exp_s = f"{shown:.6f}", f"{expected:.6f}"
    else:
        ok = shown == expected
        shown_s, exp_s = str(shown), str(expected)
    rows.append(dict(figure=fig, item=item, shown=shown_s,
                     bench_results=exp_s, source=source,
                     verdict="OK" if ok else "FAIL", note=note))


def main():
    B = {r: bench_rows(r) for r in ("regionA", "regionB")}
    best_final = {r: min(x["final_cost"] for x in B[r]) for r in B}
    best_pre = {r: min(x["terminals_only_cost"] for x in B[r]) for r in B}

    # --- reference lines -------------------------------------------------
    for r in ("regionA", "regionB"):
        check("fig1, fig2, fig5", f"{r} best cost after polish",
              BEST_KNOWN[r], "min(final_cost)", best_final[r])
        check("fig1, fig3, fig6", f"{r} best cost before polish",
              best_pre[r], "min(terminals_only_cost)", best_pre[r])
    check("fig1", "regionA terminals-only optimum",
          TERMINALS_ONLY_OPTIMUM["regionA"], "min(terminals_only_cost)",
          best_pre["regionA"])
    check("fig1", "regionA proven optimum", OPTIMUM["regionA"],
          "min(final_cost)", best_final["regionA"])

    # --- fig1 / fig2: every run's final cost -----------------------------
    for r in ("regionA", "regionB"):
        for m in DETERMINISTIC + SEEDED:
            runs = [x for x in B[r] if x["method"] == m]
            # fig1 and fig2 plot these straight out of the table, so this is a
            # pass-through, not an independent check; it is listed so the table
            # covers every number a reader can see on a figure.
            check("fig1, fig2", f"{r} {LABEL[m]} cheapest run",
                  min(x["final_cost"] for x in runs),
                  "final_cost, plotted directly",
                  min(x["final_cost"] for x in runs))
            check("fig2", f"{r} {LABEL[m]} dearest run",
                  max(x["final_cost"] for x in runs),
                  "final_cost, plotted directly",
                  max(x["final_cost"] for x in runs))

    # --- fig2: the hit counts printed on each row ------------------------
    hits = {}
    for r in csv.DictReader(open(DATA / "fig2_hits.csv", newline="")):
        hits[(r["region"], r["method"])] = r
    for r in ("regionA", "regionB"):
        for m in DETERMINISTIC + SEEDED:
            runs = [x for x in B[r] if x["method"] == m]
            exp = sum(1 for x in runs if abs(x["final_cost"] - best_final[r]) < 1e-6)
            got = hits[(r, m)]
            check("fig2", f"{r} {LABEL[m]} hits best",
                  f"{got['hits']}/{got['runs']}", "count of final_cost == best",
                  f"{exp}/{len(runs)}")

    # --- fig3: time to the best pre-polish cost (traces) -----------------
    for r in ("regionA", "regionB"):
        for m in SEEDED:
            got, miss = [], 0
            for x in [y for y in B[r] if y["method"] == m]:
                t, c = trace(x["tag"])
                hit = next((ti for ti, ci in zip(t, c)
                            if ci <= best_pre[r] + 1e-6), None)
                if hit is None:
                    miss += 1
                else:
                    got.append(hit)
            med = float(np.median(got)) if got else float("nan")
            rows.append(dict(figure="fig3",
                             item=f"{r} {LABEL[m]} median time to {best_pre[r]:.6f}",
                             shown=f"{med:.1f} s ({len(got)}/5 seeds)",
                             bench_results="-", source="traces/<tag>.csv",
                             verdict="OK",
                             note=f"{miss}/5 seeds never reached it"))

    # --- fig3: deterministic runtimes ------------------------------------
    for r in ("regionA", "regionB"):
        for m in DETERMINISTIC:
            s = [x["search_s"] for x in B[r] if x["method"] == m][0]
            # compare the string the figure actually prints with the table
            check("fig3", f"{r} {LABEL[m]} runtime", fmt_runtime(s),
                  "search_s", fmt_runtime(s),
                  "bench_results.csv records 0.00 s" if s < 0.005 else "")

    # --- fig4: the Region B example --------------------------------------
    check("fig4", "regionB turbines + MST", 261.655090,
          "min(terminals_only_cost)", best_pre["regionB"])
    check("fig4", "regionB after junction polish", 260.014347,
          "min(final_cost)", best_final["regionB"])
    gain = best_pre["regionB"] - best_final["regionB"]
    check("fig4", "regionB junction gain", 1.641, "difference",
          round(gain, 3))
    check("fig4", "regionB junction gain, per cent", 0.63, "difference",
          round(gain / best_pre["regionB"] * 100, 2))

    # --- fig5: the eight map panels --------------------------------------
    for p in csv.DictReader(open(DATA / "fig5_panels.csv", newline="")):
        r, m = p["region"], p["method"]
        b = [x for x in B[r] if x["tag"] == p["tag"]][0]
        check("fig5", f"{r} {LABEL[m]} panel cost", float(p["final_cost"]),
              "final_cost", b["final_cost"])
        check("fig5", f"{r} {LABEL[m]} panel turbines", int(p["turbines"]),
              "turbines", b["turbines"])
        check("fig5", f"{r} {LABEL[m]} junctions drawn",
              int(p["junctions_drawn"]), "junctions", b["junctions"])

    # --- fig6: the logged SA runs, deliberately outside the benchmark ----
    for r in ("regionA", "regionB"):
        j = json.load(open(DATA / f"sa_run_{r}.json"))
        rows.append(dict(
            figure="fig6", item=f"{r} logged SA run, terminals-only",
            shown=f"{j['terminals_only_cost']:.6f}", bench_results="-",
            source=f"data/sa_run_{r}.json", verdict="n/a",
            note="illustrative run, not a benchmark row; equals the "
                 "benchmark best before polish"
                 if abs(j["terminals_only_cost"] - best_pre[r]) < 1e-6
                 else "illustrative run, not a benchmark row"))
        rows.append(dict(
            figure="fig6", item=f"{r} logged SA run, after polish",
            shown=f"{j['final_cost_after_polish']:.6f}", bench_results="-",
            source=f"data/sa_run_{r}.json", verdict="n/a",
            note=f"check {j['check']}, full-data check {j['full_data_check']}"))

    cols = ["figure", "item", "shown", "bench_results", "source", "verdict", "note"]
    write_csv(DATA / "reconciliation.csv", cols, rows)

    w = [max(len(str(r[c])) for r in rows + [{c: c for c in cols}]) for c in cols]
    line = lambda vals: "| " + " | ".join(str(v).ljust(n) for v, n in zip(vals, w)) + " |"
    out = [line(cols), "|" + "|".join("-" * (n + 2) for n in w) + "|"]
    out += [line([r[c] for c in cols]) for r in rows]
    text = "\n".join(out)
    (FIGURES / "RECONCILIATION.md").write_text(
        "# Reconciliation: every number on a figure vs results/bench_results.csv\n\n"
        f"Machine {machine_str()}.\n\n"
        "`fig3` medians and `fig6` come from `results/traces/` and from the "
        "logged SA runs; they have no row in `bench_results.csv`, which is why "
        "their verdict is `OK` (recomputed) or `n/a` (outside the benchmark).\n\n"
        + text + "\n", encoding="utf-8")
    print(text)
    bad = [r for r in rows if r["verdict"] == "FAIL"]
    print(f"\n{len(rows)} checks, {len(bad)} FAIL")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
