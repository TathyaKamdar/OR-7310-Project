"""Figure 4: the solution pipeline. A diagram, no data."""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mv_common import INK, INK2, MUTED, RC, SURFACE, save

plt.rcParams.update(RC)

BLUE, GREEN, AMBER, VIOLET = "#2a78d6", "#1baf7a", "#eda100", "#6250d6"

STEPS = [
    ("Choose\nturbines",
     "8 methods:\nNN, NN+LS, Greedy,\nKnapsack DP, GRASP,\nSA, Tabu, Memetic", BLUE),
    ("Cables: MST", "exact for the\nchosen turbines", GREEN),
    ("Junction polish", "add Y-splits\nwhere they pay", GREEN),
    ("Optional:\nexact re-cabling", "AMPL + Gurobi", AMBER),
    ("Independent\ncheck", "re-scored on\nthe full data", VIOLET),
    ("Verified plan", "cost, energy and\nconnectivity confirmed", INK),
]

X0, W, GAP = 1.5, 14.6, 2.1
TOP, H = 56.0, 26.0


def main():
    fig, ax = plt.subplots(figsize=(16.0, 6.6))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    ax.grid(visible=False)

    ax.text(X0, 97, "How a plan is built and checked", fontsize=18, color=INK,
            va="top")
    ax.text(X0, 88,
            "The cabling step is exact: for a fixed turbine set the cheapest "
            "network is the minimum spanning tree. Only the turbine choice is "
            "heuristic.", fontsize=12, color=INK2, va="top")

    for i, (title, sub, colour) in enumerate(STEPS):
        x = X0 + i * (W + GAP)
        ax.add_patch(FancyBboxPatch(
            (x, TOP), W, H, boxstyle="round,pad=0.3,rounding_size=1.4",
            linewidth=1.8, edgecolor=colour, facecolor=SURFACE, zorder=3))
        ax.text(x + W / 2, TOP + H - 2.4, title, ha="center", va="top",
                fontsize=12.5, color=INK, fontweight="bold", zorder=4,
                linespacing=1.35)
        ax.text(x + W / 2, TOP + 2.6, sub, ha="center", va="bottom",
                fontsize=10.5, color=INK2, zorder=4, linespacing=1.4)
        if i < len(STEPS) - 1:
            ax.add_patch(FancyArrowPatch(
                (x + W + 0.2, TOP + H / 2), (x + W + GAP - 0.2, TOP + H / 2),
                arrowstyle="-|>", mutation_scale=16, linewidth=1.6,
                color=MUTED, zorder=2))

    # the Region B example, under the two steps it refers to
    xa = X0 + 1 * (W + GAP) + W / 2          # cables: MST
    xb = X0 + 2 * (W + GAP) + W / 2          # junction polish
    for x, cap in ((xa, "261.655\nturbines + MST"),
                   (xb, "260.014\nafter the junction polish")):
        ax.plot([x, x], [TOP - 1.0, 40.0], color=MUTED, linewidth=0.9,
                linestyle=(0, (2, 2)), zorder=1)
        ax.text(x, 30.0, cap, ha="center", va="top", fontsize=12, color=INK,
                linespacing=1.5)
    ax.add_patch(FancyArrowPatch((xa + 4.4, 36.0), (xb - 4.4, 36.0),
                                 arrowstyle="-|>", mutation_scale=16,
                                 linewidth=1.8, color=GREEN, zorder=2))
    ax.text((xa + xb) / 2, 38.4, "-1.641  (0.63%)", ha="center", va="bottom",
            fontsize=12, color=GREEN)
    ax.text(X0, 36.0, "Region B, best plan:", ha="left", va="center",
            fontsize=12, color=INK2)

    ax.text(X0, 10.0,
            "Costs in million EUR, lower is better. Machine M1. The exact "
            "re-cabling step is optional: the full Region B model is never run.",
            fontsize=10.5, color=MUTED, va="top")

    save(fig, "fig4_pipeline")
    plt.close(fig)


if __name__ == "__main__":
    main()
