import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from load_data import load_instance


def load_landscape(path):
    out = {}
    for stmt in Path(path).read_text().split(";"):
        if ":=" not in stmt:
            continue
        head, body = stmt.split(":=", 1)
        head = " ".join(head.split())
        if head == "param h":
            a = np.fromstring(body, sep=" ").reshape(-1, 3)
            out["hu"], out["hv"], out["h"] = a[:, 0].astype(np.int64), a[:, 1].astype(np.int64), a[:, 2]
        elif head == "param s_turbine":
            a = np.fromstring(body, sep=" ").reshape(-1, 2)
            out["s"] = {int(k): float(x) for k, x in a}
    return out


def knapsack_min(cost, q, Q, scale=1000):
    """Return the exact min cost to reach energy >= Q; energies are rounded UP so the bound stays valid."""
    qs = np.ceil(q * scale).astype(int); Qs = int(math.ceil(Q * scale))
    dp = np.full(Qs + 1, np.inf); dp[0] = 0.0
    for k in range(len(q)):
        cand = np.full(Qs + 1, np.inf); tgt = np.minimum(np.arange(Qs + 1) + qs[k], Qs)
        np.minimum.at(cand, tgt, dp + cost[k]); dp = np.minimum(dp, cand)
    return dp[Qs]


def main(region):
    base = HERE / "datasets" / region
    d = load_instance(base / f"{region}.dat"); L = load_landscape(base / f"{region}_landscape.dat")
    assert np.array_equal(d["eu"], L["hu"]) and np.array_equal(d["ev"], L["hv"]), "edge order differs"
    P = list(d["P"]); n = max(d["V"]) + 1
    q = np.array([d["q"][v] for v in P]); w = np.array([d["w"][v] for v in P]); s = np.array([L["s"][v] for v in P])
    print(f"{region}: valid Part B lower bounds on the FULL instance")
    for a in (0, 0.25, 0.5, 0.75, 1):
        be = a * d["ec"] + (1 - a) * L["h"]
        m = np.full(n, np.inf); np.minimum.at(m, d["eu"], be); np.minimum.at(m, d["ev"], be)
        lb = knapsack_min(a * w + (1 - a) * s + m[P], q, d["Q"])
        print(f"  alpha {a:<4}: lower bound {lb:.4f}")


if __name__ == "__main__":
    main(sys.argv[1])
