"""Figure 5: map gallery. Four plans per region on identical axes.

Turbines that differ from the GRASP plan are marked: "added" means this method
built a site GRASP left out, "dropped" means GRASP built it and this method did
not. Free grid links between substations are never drawn -- they already exist.
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mv_common import (BEST_KNOWN, GRID, INK, INK2, LABEL, MUTED, RC, SURFACE,
                       bench_rows, geometry, plan_edges, plan_nodes, save,
                       write_csv)

plt.rcParams.update(RC)

CABLE = "#2a78d6"
SUB = "#eb6834"
JUNC = "#1baf7a"
ADDED = "#6250d6"
DROPPED = "#b0468c"

TITLE = {
    "regionB": "regionB: SA and GRASP pick exactly the same 46 turbines; "
               "NN and Greedy differ by a handful of sites",
    "regionA": "regionA: the best plan builds 9 turbines and 2 junctions; "
               "every construction builds 10 turbines and no junction",
}

PANELS = {
    "regionB": ["nn", "greedy", "sa", "grasp"],
    "regionA": ["nn", "greedy", "nn_ls", "grasp"],
}


def best_tag(rows, method):
    """(tag, row) of the cheapest final cost for a method; seeds 1-5 only."""
    cand = [r for r in rows if r["method"] == method]
    if not cand:
        return None, None
    r = min(cand, key=lambda r: r["final_cost"])
    return r["tag"], r


def panel(ax, I, pos, tag, row, ref_turbines, is_ref):
    F, P = set(I.F), set(I.P)
    nodes = plan_nodes(tag)
    edges = plan_edges(tag)
    chosen = set(v for v in nodes if v in P)
    used_j = [v for v in nodes if v not in P and v not in F]

    ax.set_aspect("equal")
    ax.grid(visible=False)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xticks([])
    ax.set_yticks([])

    unchosen = [v for v in I.P if v not in chosen]
    if unchosen:
        U = np.array([pos[v] for v in unchosen])
        ax.scatter(U[:, 0], U[:, 1], s=13, facecolor="none", edgecolor=GRID,
                   linewidth=0.8, zorder=2)

    for u, v, c in edges:
        if c <= 1e-9 and u in F and v in F:
            continue                      # free grid link, not a built cable
        a, b = pos[u], pos[v]
        ax.plot([a[0], b[0]], [a[1], b[1]], color=CABLE, linewidth=1.3,
                solid_capstyle="round", alpha=0.9, zorder=3)

    if used_j:
        Jp = np.array([pos[v] for v in used_j])
        ax.scatter(Jp[:, 0], Jp[:, 1], s=20, marker="D", color=JUNC,
                   edgecolor=SURFACE, linewidth=0.7, zorder=4)

    added = sorted(chosen - ref_turbines)
    dropped = sorted(ref_turbines - chosen)
    same = sorted(chosen & ref_turbines) if not is_ref else sorted(chosen)

    if same:
        S = np.array([pos[v] for v in same])
        ax.scatter(S[:, 0], S[:, 1], s=34, color=CABLE, edgecolor=SURFACE,
                   linewidth=0.9, zorder=5)
    if added and not is_ref:
        A = np.array([pos[v] for v in added])
        ax.scatter(A[:, 0], A[:, 1], s=66, color=ADDED, edgecolor=SURFACE,
                   linewidth=1.0, zorder=6)
    if dropped and not is_ref:
        D = np.array([pos[v] for v in dropped])
        ax.scatter(D[:, 0], D[:, 1], s=78, marker="o", facecolor="none",
                   edgecolor=DROPPED, linewidth=1.9, zorder=6)

    Fp = np.array([pos[v] for v in I.F])
    ax.scatter(Fp[:, 0], Fp[:, 1], s=72, marker="s", color=SUB,
               edgecolor=SURFACE, linewidth=1.1, zorder=7)

    name = LABEL[row["method"]]
    if row["seed_i"]:
        name += f" (seed {row['seed_i']})"
    ax.set_title(f"{name}  -  {row['final_cost']:.3f}  -  {row['turbines']} turbines",
                 fontsize=13, color=INK, pad=7)
    if not is_ref:
        if added or dropped:
            note = (f"{len(added)} turbine(s) added, {len(dropped)} dropped, "
                    f"compared with the GRASP plan")
        else:
            note = "exactly the same turbines as the GRASP plan"
        ax.text(0.5, -0.02, note, transform=ax.transAxes, ha="center",
                va="top", fontsize=11, color=INK2)
    else:
        ax.text(0.5, -0.03, "reference plan", transform=ax.transAxes,
                ha="center", va="top", fontsize=10.5, color=MUTED)
    return len(added), len(dropped), len(used_j)


def do_region(region, audit):
    rows = bench_rows(region)
    I, pos = geometry(region)

    ref_tag, ref_row = best_tag(rows, "grasp")
    ref_turbines = set(v for v in plan_nodes(ref_tag) if v in set(I.P))

    allpos = np.array([pos[v] for v in list(I.P) + list(I.F)])
    pad = 0.05 * max(np.ptp(allpos[:, 0]), np.ptp(allpos[:, 1]))
    xlim = (allpos[:, 0].min() - pad, allpos[:, 0].max() + pad)
    ylim = (allpos[:, 1].min() - pad, allpos[:, 1].max() + pad)

    aspect = (ylim[1] - ylim[0]) / (xlim[1] - xlim[0])
    width = 13.0
    panel_w = (width - 1.4) / 2
    height = 2 * panel_w * aspect + 3.2      # titles, row notes and the legend
    fig, axes = plt.subplots(2, 2, figsize=(width, height))
    for ax, method in zip(axes.ravel(), PANELS[region]):
        ax.set_box_aspect(aspect)            # the map always fills its panel
        tag, row = best_tag(rows, method)
        a, d, j = panel(ax, I, pos, tag, row, ref_turbines, tag == ref_tag)
        ax.set_xlim(*xlim)
        ax.set_ylim(*ylim)
        audit.append(dict(region=region, method=method, tag=tag,
                          final_cost=f"{row['final_cost']:.6f}",
                          turbines=row["turbines"],
                          junctions_bench=row["junctions"],
                          junctions_drawn=j, added_vs_grasp=a,
                          dropped_vs_grasp=d))

    best = BEST_KNOWN[region]
    fig.suptitle(TITLE[region], fontsize=16.5, color=INK, y=1 - 0.34 / height)
    fig.text(0.5, 1 - 0.70 / height,
             f"Cost in million EUR, lower is better; best known {best:.6f}. "
             f"Panels share axes. Machine M1.",
             ha="center", fontsize=11.5, color=INK2)

    handles = [
        Line2D([], [], marker="s", linestyle="none", markerfacecolor=SUB,
               markeredgecolor=SURFACE, markersize=9, label="substation"),
        Line2D([], [], marker="o", linestyle="none", markerfacecolor=CABLE,
               markeredgecolor=SURFACE, markersize=8, label="turbine, same as GRASP"),
        Line2D([], [], marker="o", linestyle="none", markerfacecolor=ADDED,
               markeredgecolor=SURFACE, markersize=9, label="turbine added vs GRASP"),
        Line2D([], [], marker="o", linestyle="none", markerfacecolor="none",
               markeredgecolor=DROPPED, markeredgewidth=1.9, markersize=9,
               label="turbine dropped vs GRASP"),
        Line2D([], [], marker="D", linestyle="none", markerfacecolor=JUNC,
               markeredgecolor=SURFACE, markersize=7, label="junction used"),
        Line2D([], [], marker="o", linestyle="none", markerfacecolor="none",
               markeredgecolor=MUTED, markersize=7, label="site not built"),
        Line2D([], [], color=CABLE, linewidth=1.8, label="cable built"),
    ]
    fig.legend(handles=handles, frameon=False, fontsize=11, ncol=4,
               loc="lower center", bbox_to_anchor=(0.5, 0.012),
               handletextpad=0.6, columnspacing=2.0)
    fig.tight_layout(rect=(0.0, 1.0 / height, 1.0, 1.0 - 0.95 / height))
    save(fig, f"fig5_maps_{region}")
    plt.close(fig)


def main():
    audit = []
    for region in ("regionB", "regionA"):
        do_region(region, audit)
    write_csv(Path(__file__).resolve().parent.parent / "data" / "fig5_panels.csv",
              ["region", "method", "tag", "final_cost", "turbines",
               "junctions_bench", "junctions_drawn", "added_vs_grasp",
               "dropped_vs_grasp"], audit)
    for r in audit:
        print("  " + " | ".join(str(v) for v in r.values()))


if __name__ == "__main__":
    main()
