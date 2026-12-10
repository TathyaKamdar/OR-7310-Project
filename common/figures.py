"""Generate report figures.

Usage:
    python figures.py            all figures
    python figures.py --maps     maps only
    python figures.py --charts   charts only

Outputs PNGs to results/figures/.

Node positions are not supplied in the data. They are recovered by classical
MDS on the cost matrix of the non-substation points (cost / 1.3 = km), with
each substation placed by least squares after removing the fixed +2.8
connection charge. Rotation, reflection and translation are arbitrary.
"""
import argparse
import csv
import sys
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
RES = BASE / "results"
FIG = RES / "figures"

SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK2 = "#52514e"
MUTED = "#a8a7a1"
GRID = "#e6e5e1"
S1, S2, S3, S4 = "#2a78d6", "#eb6834", "#1baf7a", "#eda100"

KM = 1.3         # cable cost per km
SUB_FIXED = 2.8  # fixed charge on a substation connection

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
    "savefig.facecolor": SURFACE, "font.size": 9,
    "text.color": INK, "axes.labelcolor": INK2, "axes.edgecolor": GRID,
    "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "grid.linestyle": "-", "axes.axisbelow": True,
    "figure.dpi": 160, "savefig.bbox": "tight",
})

METHODS = ["nn", "nn_ls", "greedy", "knapsack", "grasp", "sa", "tabu", "memetic"]
SEEDED = ["grasp", "sa", "tabu", "memetic"]
PROVEN_A = 54.94920619450375   # regionA optimum, gap 0.0000%


def rows(path):
    """Return the rows of a CSV under results/, or an empty list."""
    p = RES / path
    return list(csv.DictReader(open(p, newline=""))) if p.is_file() else []


def title(ax, main, sub=None):
    """Set a left-aligned title with an optional subtitle line."""
    ax.set_title(main, loc="left", fontsize=11, color=INK, pad=14 if sub else 6)
    if sub:
        ax.text(0, 1.015, sub, transform=ax.transAxes, fontsize=8.5,
                color=INK2, va="bottom")


def fig_methods():
    """Plot every benchmark run per region as a dot plot."""
    data = rows("bench_results.csv")
    for region, ref, reflab in (
            ("regionA", PROVEN_A, "proven optimum 54.949206"),
            ("regionB", 260.014347, "best known 260.014347")):
        sel = [r for r in data if r["region"] == region and r["check"] == "PASS"]
        if not sel:
            continue
        present = [m for m in METHODS if any(r["method"] == m for r in sel)]
        fig, ax = plt.subplots(figsize=(8.4, 4.1))
        ax.grid(axis="y", visible=False)

        best_overall = min(float(r["final_cost"]) for r in sel)
        for i, m in enumerate(present):
            vals = [float(r["final_cost"]) for r in sel if r["method"] == m]
            y = len(present) - 1 - i
            jit = np.linspace(-0.11, 0.11, len(vals)) if len(vals) > 1 else [0.0]
            hit = [v for v in vals if abs(v - best_overall) < 1e-6]
            miss = [v for v in vals if abs(v - best_overall) >= 1e-6]
            ax.scatter(miss, [y + j for v, j in zip(vals, jit)
                              if abs(v - best_overall) >= 1e-6],
                       s=34, facecolor="none", edgecolor=S1, linewidth=1.4,
                       zorder=3)
            ax.scatter(hit, [y + j for v, j in zip(vals, jit)
                             if abs(v - best_overall) < 1e-6],
                       s=40, color=S2, edgecolor=SURFACE, linewidth=1.2, zorder=4)
            ax.text(-0.012, y, m, transform=ax.get_yaxis_transform(),
                    ha="right", va="center", fontsize=9.5,
                    color=INK if min(vals) <= best_overall + 1e-6 else INK2)
            n = len(vals)
            spread = max(vals) - min(vals)
            note = ""
            if n > 1:
                note = (f"  {n} seeds, all equal" if spread < 1e-9
                        else f"  {n} seeds, spread {spread:.6f}")
            ax.text(1.005, y, f"{min(vals):.6f}{note}",
                    transform=ax.get_yaxis_transform(), ha="left", va="center",
                    fontsize=8, color=INK2, family="monospace")

        ax.axvline(ref, color=MUTED, linewidth=1, zorder=1)
        ax.text(ref, -0.52, "  " + reflab, fontsize=8, color=INK2, va="bottom")
        ax.set_yticks([])
        ax.set_ylim(-0.6, len(present) - 0.35)
        ax.set_xlabel("plan cost, million EUR   (lower is better)")
        title(ax, f"{region}: every benchmark run",
              "one ring per run; filled dot = reached the best cost found")
        fig.savefig(FIG / f"fig1_methods_{region}.png")
        plt.close(fig)
        print(f"  fig1_methods_{region}.png")


def fig_convergence():
    """Plot best-cost-over-time for the seeded methods on regionB."""
    colors = dict(zip(SEEDED, [S1, S2, S3, S4]))
    styles = dict(zip(SEEDED, ["-", (0, (5, 1.6)), (0, (1.4, 1.4)), (0, (6, 1.6, 1.4, 1.6))]))
    fig, ax = plt.subplots(figsize=(7.6, 4.2))
    drawn = []
    for m in SEEDED:
        p = RES / "traces" / f"regionB_{m}_s1.csv"
        if not p.is_file():
            continue
        t, c = [], []
        for r in csv.DictReader(open(p, newline="")):
            t.append(float(r["seconds"]))
            c.append(float(r["best_terminals_only_cost"]))
        t.append(300.0)
        c.append(c[-1])
        ax.step(t, c, where="post", color=colors[m], linewidth=1.8,
                linestyle=styles[m], zorder=3, label=m)
        drawn.append((m, t[-1], c[-1]))

    best = 261.655090
    ax.axhline(best, color=MUTED, linewidth=1, zorder=1)
    ax.text(0.055, best, " best terminals-only cost 261.655090",
            fontsize=8, color=INK2, va="top")

    # nn_ls is a single deterministic construction, not a search trace.
    ax.scatter([0.52], [best], s=90, marker="*", color=INK, zorder=6)
    ax.annotate("nn_ls lands here in 0.5 s\nwithout searching at all",
                (0.52, best), textcoords="offset points", xytext=(14, 26),
                fontsize=8.5, color=INK,
                arrowprops=dict(arrowstyle="-", color=MUTED, linewidth=0.9))
    ax.set_xscale("log")
    ax.set_xlim(0.05, 300)
    ax.set_xlabel("seconds of search (log scale)")
    ax.set_ylabel("best terminals-only cost, million EUR")
    ax.legend(frameon=False, loc="upper right", fontsize=8.5, ncol=2)
    title(ax, "regionB: what 300 seconds of search actually buys",
          "seed 1 of each seeded method; line style repeats the colour, so the "
          "four are told apart without it")
    fig.savefig(FIG / "fig2_convergence_regionB.png")
    plt.close(fig)
    print("  fig2_convergence_regionB.png")


def fig_tradeoff():
    """Plot cost against landscape impact, one panel per region."""
    data = rows("summary_partb.csv")
    if not data:
        return
    fig, axes = plt.subplots(1, 2, figsize=(8.6, 4.0))
    for ax, region in zip(axes, ["regionA", "regionB"]):
        sel = sorted([r for r in data if r["region"] == region],
                     key=lambda r: float(r["alpha"]))
        if not sel:
            continue
        C = [float(r["heur_C"]) for r in sel]
        L = [float(r["heur_L"]) for r in sel]
        ax.plot(C, L, color=S1, linewidth=1.4, zorder=2, alpha=0.75)
        ax.scatter(C, L, s=46, color=S1, edgecolor=SURFACE, linewidth=1.2, zorder=3)

        # Several alphas can return the same plan; label each plan once.
        seen = []
        for r, c, l in zip(sel, C, L):
            a = f"{float(r['alpha']):g}"
            for g in seen:
                if abs(g["c"] - c) < 1e-4 and abs(g["l"] - l) < 1e-4:
                    g["a"].append(a)
                    break
            else:
                seen.append(dict(c=c, l=l, a=[a]))
        for i, g in enumerate(seen):
            dx, dy = (8, 6) if i % 2 == 0 else (8, -14)
            ax.annotate("α=" + ", ".join(g["a"]), (g["c"], g["l"]),
                        textcoords="offset points", xytext=(dx, dy),
                        fontsize=8.5, color=INK2)
        ax.set_xlabel("cost C, million EUR")
        ax.set_ylabel("landscape impact L" if region == "regionA" else "")
        span_c = (max(C) - min(C)) / min(C) * 100
        span_l = (max(L) - min(L)) / min(L) * 100
        title(ax, region, f"{len(seen)} distinct plans   •   cost range "
                          f"{span_c:.1f}%   impact range {span_l:.1f}%")
        ax.margins(x=0.18, y=0.16)
    fig.suptitle("Part B: what cheaper cabling costs in landscape impact",
                 x=0.09, ha="left", fontsize=11.5, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(FIG / "fig3_partb_tradeoff.png")
    plt.close(fig)
    print("  fig3_partb_tradeoff.png")


def geometry(region):
    """Return (instance, positions in km, MDS stress, substation residuals)."""
    import benchmark as B
    I = B.Inst(region)
    F = set(I.F)
    nonF = [v for v in I.V if v not in F]
    ix = [I.idx[v] for v in nonF]
    D = I.C[np.ix_(ix, ix)] / KM
    n = len(nonF)
    J = np.eye(n) - np.ones((n, n)) / n
    Bm = -0.5 * J @ (D ** 2) @ J
    vals, vecs = np.linalg.eigh(Bm)
    k = np.argsort(vals)[::-1][:2]
    X = vecs[:, k] * np.sqrt(np.maximum(vals[k], 0.0))

    R = np.linalg.norm(X[:, None, :] - X[None, :, :], axis=-1)
    iu = np.triu_indices(n, 1)
    stress = np.sqrt(((R[iu] - D[iu]) ** 2).sum() / (D[iu] ** 2).sum())

    pos = {v: X[i] for i, v in enumerate(nonF)}
    sub_res = []
    for f in I.F:
        row = I.C[I.idx[f], ix]
        ok = np.isfinite(row) & (row > 0)
        if ok.sum() < 3:
            pos[f] = X.mean(axis=0)
            continue
        d = (row[ok] - SUB_FIXED) / KM
        pts = X[ok]
        from scipy.optimize import least_squares
        g = pts[np.argmin(d)]
        sol = least_squares(
            lambda p: np.linalg.norm(pts - p, axis=1) - d, g)
        pos[f] = sol.x
        sub_res.append(float(np.sqrt(np.mean(sol.fun ** 2))))
    return I, pos, stress, sub_res


def draw_map(region, tag, plan_dir, outfile, headline):
    """Draw one plan over the reconstructed layout."""
    I, pos, stress, sub_res = geometry(region)
    nodes = [int(r["node_id"]) for r in
             csv.DictReader(open(plan_dir / f"{tag}_nodes.csv", newline=""))]
    edges = [(int(r["u"]), int(r["v"]), float(r["cost_million_EUR"])) for r in
             csv.DictReader(open(plan_dir / f"{tag}_edges.csv", newline=""))]
    F, P = set(I.F), set(I.P)
    chosen = [v for v in nodes if v in P]
    used_j = [v for v in nodes if v not in P and v not in F]

    fig, ax = plt.subplots(figsize=(7.4, 6.4))
    ax.set_aspect("equal")
    ax.grid(visible=False)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xticks([]); ax.set_yticks([])

    unchosen = [v for v in I.P if v not in set(chosen)]
    if unchosen:
        U = np.array([pos[v] for v in unchosen])
        ax.scatter(U[:, 0], U[:, 1], s=16, facecolor="none", edgecolor=MUTED,
                   linewidth=0.8, zorder=2)
    for u, v, c in edges:
        if c <= 1e-9 and u in F and v in F:
            continue          # existing grid link, not a built cable
        a, b = pos[u], pos[v]
        ax.plot([a[0], b[0]], [a[1], b[1]], color=S1, linewidth=1.5,
                solid_capstyle="round", zorder=3)
    if used_j:
        Jp = np.array([pos[v] for v in used_j])
        ax.scatter(Jp[:, 0], Jp[:, 1], s=26, marker="D", color=S3,
                   edgecolor=SURFACE, linewidth=0.9, zorder=4)
    if chosen:
        Cp = np.array([pos[v] for v in chosen])
        ax.scatter(Cp[:, 0], Cp[:, 1], s=46, color=S1, edgecolor=SURFACE,
                   linewidth=1.1, zorder=5)
    Fp = np.array([pos[v] for v in I.F])
    ax.scatter(Fp[:, 0], Fp[:, 1], s=96, marker="s", color=S2,
               edgecolor=SURFACE, linewidth=1.3, zorder=6)

    def key(marker, face, edge):
        return dict(marker=marker, linestyle="none", markerfacecolor=face,
                    markeredgecolor=edge, markeredgewidth=1.1)

    handles = [
        Line2D([], [], **key("s", S2, SURFACE), markersize=9,
               label=f"substation ({len(I.F)})"),
        Line2D([], [], **key("o", S1, SURFACE), markersize=8,
               label=f"turbine built ({len(chosen)})"),
        Line2D([], [], **key("D", S3, SURFACE), markersize=7,
               label=f"junction used ({len(used_j)})"),
        Line2D([], [], **key("o", "none", MUTED), markersize=7,
               label=f"turbine not built ({len(unchosen)})"),
        Line2D([], [], color=S1, linewidth=1.6, label="cable built"),
    ]
    ax.legend(handles=handles, frameon=False, fontsize=8.5, ncol=5,
              loc="upper center", bbox_to_anchor=(0.5, -0.015),
              handletextpad=0.5, columnspacing=1.5)

    # Frame to the drawn points so the equal-aspect axes leave no empty band.
    shown = np.array([pos[v] for v in set(nodes) | set(I.P) | set(I.F)])
    (x0, y0), (x1, y1) = shown.min(axis=0), shown.max(axis=0)
    mx, my = 0.06 * (x1 - x0), 0.06 * (y1 - y0)
    ax.set_xlim(x0 - mx, x1 + mx)
    ax.set_ylim(y0 - my, y1 + my)
    w = 7.4
    fig.set_size_inches(w, max(3.4, min(8.2, w * (y1 - y0) / (x1 - x0))) + 1.2)

    note = ("reconstructed from cable costs: the recovered geometry is exact "
            f"(MDS stress {stress:.0e}), but orientation and position are arbitrary")
    if len(I.F) > 1:
        note += (f"\nthe {len(I.F)} substations are already joined to each other by "
                 "the existing zero-cost grid, which is not drawn")
    ax.set_title(headline, loc="left", fontsize=11.5, color=INK, pad=24)
    ax.text(0, 1.008, note, transform=ax.transAxes, fontsize=8,
            color=INK2, va="bottom", linespacing=1.5)
    fig.savefig(FIG / outfile)
    plt.close(fig)
    sr = f"{max(sub_res):.1e}" if sub_res else "n/a"
    print(f"  {outfile}   (stress {stress:.1e}, worst substation residual {sr} km)")


def fig_maps():
    """Draw the cheapest and lowest-impact plan for each region."""
    jobs = [
        ("regionA", "regionA_base3600", RES, "fig4_map_regionA_cost.png",
         "regionA, cheapest plan — proven optimal, 54.949206"),
        ("regionA", "regionA_pb_a00_s1", RES / "partb" / "plans",
         "fig5_map_regionA_alpha0.png",
         "regionA, lowest landscape impact (α=0) — cost 59.956840"),
        ("regionB", "regionB_nn_ls", RES / "plans", "fig6_map_regionB_cost.png",
         "regionB, cheapest plan found — 260.014347"),
        ("regionB", "regionB_pb_a00_s1", RES / "partb" / "plans",
         "fig7_map_regionB_alpha0.png",
         "regionB, lowest landscape impact (α=0) — cost 275.459275"),
    ]
    for region, tag, d, out, head in jobs:
        if not (d / f"{tag}_nodes.csv").is_file():
            print(f"  skip {out}: no plan {tag} in {d}")
            continue
        try:
            draw_map(region, tag, d, out, head)
        except Exception as exc:
            print(f"  FAILED {out}: {exc}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--maps", action="store_true")
    ap.add_argument("--charts", action="store_true")
    a = ap.parse_args()
    FIG.mkdir(parents=True, exist_ok=True)
    if not a.maps:
        fig_methods()
        fig_convergence()
        fig_tradeoff()
    if not a.charts:
        fig_maps()
    print(f"figures -> {FIG}")
