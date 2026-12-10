"""Benchmark turbine-selection heuristics with MST cabling and junction polish.

Usage:
  python benchmark.py --region regionB --method grasp --seconds 300 --seed 1
  python benchmark.py --suite overnight
"""
import argparse, csv, math, sys, time
from collections import deque
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from load_data import load_instance

RES = HERE / "results"


# ----------------------------------------------------------------------------- instance
class Inst:
    def __init__(self, region):
        d = load_instance(HERE / "datasets" / region / f"{region}.dat")
        self.d, self.region = d, region
        self.V = list(d["V"]); self.P, self.F = list(d["P"]), list(d["F"])
        n = len(self.V); self.idx = {v: i for i, v in enumerate(self.V)}
        ui = np.array([self.idx[x] for x in d["eu"]]); vi = np.array([self.idx[x] for x in d["ev"]])
        self.C = np.full((n, n), np.inf); self.C[ui, vi] = d["ec"]; self.C[vi, ui] = d["ec"]; np.fill_diagonal(self.C, 0.0)
        assert np.isfinite(self.C).all(), "expected a complete graph"
        self.p = np.array([self.idx[v] for v in self.P])        # point index of each turbine
        self.f = [self.idx[v] for v in self.F]                   # substations
        Pset, Fset = set(self.P), set(self.F)
        self.J = [i for i, v in enumerate(self.V) if v not in Pset and v not in Fset]
        self.w = np.array([d["w"][v] for v in self.P]); self.q = np.array([d["q"][v] for v in self.P]); self.Q = d["Q"]
        self.nP = len(self.P)

    def mst(self, nodes, edges=False):
        sub = self.C[np.ix_(nodes, nodes)]; m = len(nodes)
        inT = np.zeros(m, bool); inT[0] = True; dist = sub[0].copy(); par = np.zeros(m, int); tot = 0.0; E = []
        for _ in range(m - 1):
            dd = np.where(inT, np.inf, dist); j = int(np.argmin(dd)); tot += dd[j]
            if edges: E.append((nodes[par[j]], nodes[j]))
            inT[j] = True; b = sub[j] < dist; dist = np.where(b, sub[j], dist); par = np.where(b, j, par)
        return (tot, E) if edges else tot

    def nodes(self, S, junctions=()):
        return list(self.f) + [int(self.p[t]) for t in S] + list(junctions)

    def cost(self, S):                                           # terminals-only: build + MST
        return self.w[list(S)].sum() + self.mst(self.nodes(S))

    def energy(self, S):
        return self.q[list(S)].sum()


# ----------------------------------------------------------------------------- moves
def local_search(I, S, cur):
    """Improve S by first-improvement drop and swap moves, keeping the quota feasible."""
    S = set(S); improved = True
    while improved:
        improved = False; e = I.energy(S)
        for t in sorted(S, key=lambda t: I.q[t]):
            if e - I.q[t] >= I.Q:
                c = I.cost(S - {t})
                if c < cur - 1e-9: S.remove(t); cur = c; improved = True; break
        if improved: continue
        out = [t for t in range(I.nP) if t not in S]
        for a in sorted(S):
            for b in out:
                if e - I.q[a] + I.q[b] >= I.Q:
                    T = (S - {a}) | {b}; c = I.cost(T)
                    if c < cur - 1e-9: S, cur, improved = T, c, True; break
            if improved: break
    return S, cur


def construct(I, rng, alpha, C=None, w=None):
    """Build a feasible turbine set by lowest extra cost per GWh (alpha=0 greedy, alpha>0 randomised)."""
    C = I.C if C is None else C; w = I.w if w is None else w; S = set()
    while I.energy(S) < I.Q:
        cand = [t for t in range(I.nP) if t not in S]; tree = I.nodes(S)
        attach = np.array([C[I.p[t], tree].min() for t in cand])
        score = (w[cand] + attach) / I.q[cand]; lo, hi = score.min(), score.max()
        rcl = [cand[i] for i in np.flatnonzero(score <= lo + alpha * (hi - lo))]
        S.add(rcl[rng.integers(len(rcl))] if alpha > 0 else rcl[0])
    return S


def nearest_neighbour(I):
    S = set()
    while I.energy(S) < I.Q:
        cand = [t for t in range(I.nP) if t not in S]; tree = I.nodes(S)
        S.add(cand[int(np.argmin([I.C[I.p[t], tree].min() for t in cand]))])
    return S


def _knap_table(I, qs, cost, Qs):
    tabs = [np.full(Qs + 1, np.inf)]; tabs[0][0] = 0.0
    for k in range(I.nP):
        dp = tabs[-1]; cand = np.full(Qs + 1, np.inf); tgt = np.minimum(np.arange(Qs + 1) + qs[k], Qs)
        np.minimum.at(cand, tgt, dp + cost[k]); tabs.append(np.minimum(dp, cand))
    return tabs


def knapsack_select(I, extra, scale=100):
    qs = np.floor(I.q * scale).astype(int); Qs = int(math.ceil(I.Q * scale)); cost = I.w + extra
    tabs = _knap_table(I, qs, cost, Qs); S, e = set(), Qs
    for k in range(I.nP - 1, -1, -1):
        if tabs[k + 1][e] < tabs[k][e] - 1e-12:                 # turbine k was taken
            S.add(k)
            src = np.flatnonzero(np.minimum(np.arange(Qs + 1) + qs[k], Qs) == e)
            e = int(src[np.argmin(np.abs(tabs[k][src] + cost[k] - tabs[k + 1][e]))])
    return S


# ----------------------------------------------------------------------------- metaheuristics
class Tracker:
    def __init__(self): self.t0 = time.time(); self.best = math.inf; self.S = None; self.trace = []
    def update(self, S, c):
        if c < self.best - 1e-9:
            self.best, self.S = c, set(S); self.trace.append((round(time.time() - self.t0, 3), c))
    def left(self, budget): return time.time() - self.t0 < budget


def grasp(I, budget, seed, alpha=0.3):
    rng = np.random.default_rng(seed); T = Tracker()
    while T.left(budget):
        S = construct(I, rng, alpha); S, c = local_search(I, S, I.cost(S)); T.update(S, c)
    return T


def sa(I, budget, seed, T0=2.0, Tend=0.005):
    rng = np.random.default_rng(seed); T = Tracker()
    S = construct(I, rng, 0.0); cur = I.cost(S); T.update(S, cur)
    while T.left(budget):
        temp = T0 * (Tend / T0) ** ((time.time() - T.t0) / budget)
        out = [t for t in range(I.nP) if t not in S]; e = I.energy(S); r = rng.random(); Sl = list(S)
        if r < 0.7 and out:
            a = Sl[rng.integers(len(Sl))]; b = out[rng.integers(len(out))]
            if e - I.q[a] + I.q[b] < I.Q: continue
            N = (S - {a}) | {b}
        elif r < 0.85:
            a = Sl[rng.integers(len(Sl))]
            if e - I.q[a] < I.Q: continue
            N = S - {a}
        else:
            if not out: continue
            N = S | {out[rng.integers(len(out))]}
        c = I.cost(N)
        if c <= cur or rng.random() < math.exp(-(c - cur) / temp):
            S, cur = N, c; T.update(S, cur)
    return T


def tabu(I, budget, seed, tenure=(5, 10)):
    """Run tabu search over drop, swap and add moves."""
    rng = np.random.default_rng(seed); T = Tracker()
    S = construct(I, rng, 0.0); cur = I.cost(S); T.update(S, cur); tabu_until = np.zeros(I.nP); it = 0
    while T.left(budget):
        it += 1; e = I.energy(S); out = [t for t in range(I.nP) if t not in S]; moves = []
        for a in S:
            if e - I.q[a] >= I.Q: moves.append(((a,), ()))
            for b in out:
                if e - I.q[a] + I.q[b] >= I.Q: moves.append(((a,), (b,)))
        for b in out: moves.append(((), (b,)))
        best = None
        for rem, add in moves:
            N = (S - set(rem)) | set(add); c = I.cost(N)
            is_tabu = any(tabu_until[x] > it for x in rem + add)
            if (not is_tabu or c < T.best - 1e-9) and (best is None or c < best[0]): best = (c, N, rem, add)
            if not T.left(budget): break
        if best is None: tabu_until[:] = 0; continue
        c, S, rem, add = best; cur = c
        for x in rem + add: tabu_until[x] = it + rng.integers(tenure[0], tenure[1] + 1)
        T.update(S, cur)
    return T


def memetic(I, budget, seed, pop_size=12):
    """Run a memetic GA: crossover, mutate, repair to the quota, then local search."""
    rng = np.random.default_rng(seed); T = Tracker(); pop = []
    while len(pop) < pop_size and T.left(budget):
        S = construct(I, rng, 0.3); S, c = local_search(I, S, I.cost(S))
        if all(S != P for _, P in pop): pop.append((c, S)); T.update(S, c)
    while T.left(budget) and len(pop) >= 2:
        a, b = (min(rng.choice(len(pop), 2, replace=False), key=lambda i: pop[i][0]) for _ in range(2))
        A, B = pop[a][1], pop[b][1]; child = A & B; pool = list((A | B) - child); rng.shuffle(pool)
        for t in pool:
            if I.energy(child) >= I.Q: break
            child.add(t)
        if rng.random() < 0.3 and child:                         # mutation: random swap
            out = [t for t in range(I.nP) if t not in child]
            if out: child.remove(list(child)[rng.integers(len(child))]); child.add(out[rng.integers(len(out))])
        while I.energy(child) < I.Q:                             # repair
            out = [t for t in range(I.nP) if t not in child]; tree = I.nodes(child)
            sc = [(I.w[t] + I.C[I.p[t], tree].min()) / I.q[t] for t in out]; child.add(out[int(np.argmin(sc))])
        child, c = local_search(I, child, I.cost(child)); T.update(child, c)
        worst = max(range(len(pop)), key=lambda i: pop[i][0])
        if c < pop[worst][0] - 1e-9 and all(child != P for _, P in pop): pop[worst] = (c, child)
    return T


# ----------------------------------------------------------------------------- junction polish + check
def junction_polish(I, S, max_s=60, k=12):
    base = I.nodes(S)
    if len(I.J) <= 300: cand = list(I.J)
    else:
        Jarr = np.array(I.J); cand = set()
        for p in base: cand.update(Jarr[np.argsort(I.C[p, Jarr])[:k]].tolist())
        cand = sorted(cand)
    t0 = time.time(); sel = []; cur = I.mst(base); cost = lambda js: I.mst(base + js)
    while time.time() - t0 < max_s:
        imp = False
        for j in cand:
            if j in sel: continue
            c = cost(sel + [j])
            if c < cur - 1e-9: sel.append(j); cur = c; imp = True
        for j in list(sel):
            c = cost([x for x in sel if x != j])
            if c < cur - 1e-9: sel.remove(j); cur = c; imp = True
        for j in list(sel):
            for kk in cand:
                if kk in sel: continue
                trial = [x for x in sel if x != j] + [kk]; c = cost(trial)
                if c < cur - 1e-9: sel = trial; cur = c; imp = True; break
        if not imp:
            top = [j for _, j in sorted((cost(sel + [j]) - cur, j) for j in cand if j not in sel)[:50]]
            for a in range(len(top)):
                for b in range(a + 1, len(top)):
                    c = cost(sel + [top[a], top[b]])
                    if c < cur - 1e-9: sel += [top[a], top[b]]; cur = c; imp = True; break
                if imp: break
        if not imp: break
    return sel


def check(I, S, sel):
    d = I.d; base = I.nodes(S, sel); _, E = I.mst(base, edges=True)
    cables = [(I.V[a], I.V[b]) for a, b in E]; pts = {I.V[i] for i in base}
    cost = {}
    for u, v, c in zip(d["eu"], d["ev"], d["ec"]): cost[(int(u), int(v))] = c; cost[(int(v), int(u))] = c
    assert all(e in cost for e in cables), "cable not in the original data"
    adj = {x: [] for x in pts}
    for a, b in cables: adj[a].append(b); adj[b].append(a)
    seen, todo = {d["r"]}, deque([d["r"]])
    while todo:
        x = todo.popleft()
        for y in adj[x]:
            if y not in seen: seen.add(y); todo.append(y)
    turb = [I.P[t] for t in S]; energy = sum(d["q"][t] for t in turb)
    total = sum(cost[e] for e in cables) + sum(d["w"][t] for t in turb)
    ok = seen == pts and len(cables) == len(pts) - 1 and set(I.F) <= pts and energy >= d["Q"] - 1e-9
    return ok, total, energy, cables, pts, cost


# ----------------------------------------------------------------------------- run + save
FIELDS = ["region", "method", "seed", "budget_s", "search_s", "polish_s", "terminals_only_cost", "final_cost",
          "turbines", "junctions", "energy_GWh", "check", "tag"]


def run(I, method, budget, seed):
    t0 = time.time(); trace = []
    if method == "nn": S = nearest_neighbour(I)
    elif method == "nn_ls": S, _ = local_search(I, nearest_neighbour(I), I.cost(nearest_neighbour(I)))
    elif method == "greedy": S = construct(I, np.random.default_rng(0), 0.0)
    elif method == "knapsack":
        others = lambda k: [j for j in list(I.f) + list(I.p) if j != I.p[k]]
        S = knapsack_select(I, np.array([I.C[I.p[k], others(k)].min() for k in range(I.nP)]))
    else:
        T = {"grasp": grasp, "sa": sa, "tabu": tabu, "memetic": memetic}[method](I, budget, seed); S, trace = T.S, T.trace
    search_s = time.time() - t0; term = I.cost(S)
    t1 = time.time(); sel = junction_polish(I, S); polish_s = time.time() - t1
    ok, total, energy, cables, pts, cost = check(I, S, sel)
    det = method in ("nn", "nn_ls", "greedy", "knapsack")
    tag = f"{I.region}_{method}" + ("" if det else f"_s{seed}")
    (RES / "plans").mkdir(parents=True, exist_ok=True); (RES / "traces").mkdir(parents=True, exist_ok=True)
    with open(RES / "plans" / f"{tag}_nodes.csv", "w", newline="") as fh:
        wr = csv.writer(fh); wr.writerow(["node_id", "cost_million_EUR"])
        for v in sorted(pts): wr.writerow([v, I.d["w"].get(v, 0.0)])
    with open(RES / "plans" / f"{tag}_edges.csv", "w", newline="") as fh:
        wr = csv.writer(fh); wr.writerow(["u", "v", "cost_million_EUR"])
        for a, b in cables:
            u, v = (a, b) if a < b else (b, a); wr.writerow([u, v, cost[(u, v)]])
    with open(RES / "traces" / f"{tag}.csv", "w", newline="") as fh:
        wr = csv.writer(fh); wr.writerow(["seconds", "best_terminals_only_cost"]); wr.writerows(trace or [(round(search_s, 3), term)])
    row = dict(region=I.region, method=method, seed="" if det else seed, budget_s="" if det else budget,
               search_s=round(search_s, 2), polish_s=round(polish_s, 2), terminals_only_cost=round(term, 6),
               final_cost=round(total, 6), turbines=len(S), junctions=len(sel), energy_GWh=round(energy, 3),
               check="PASS" if ok else "FAIL", tag=tag)
    new = not (RES / "bench_results.csv").exists()
    with open(RES / "bench_results.csv", "a", newline="") as fh:
        wr = csv.DictWriter(fh, FIELDS)
        if new: wr.writeheader()
        wr.writerow(row)
    print(f"{tag:28s} final {total:11.6f} | terminals-only {term:11.6f} | {len(S)} turbines, {len(sel)} junctions | "
          f"search {search_s:6.1f}s + polish {polish_s:4.1f}s | {row['check']}", flush=True)
    return row


def suite_overnight():
    plan = [("regionA", 60), ("regionB", 300)]
    for region, budget in plan:
        I = Inst(region); print(f"=== {region}: {I.nP} turbines, {len(I.J)} junctions, budget {budget}s per seeded run", flush=True)
        for m in ("nn", "nn_ls", "greedy", "knapsack"): run(I, m, 0, 0)
        for m in ("grasp", "sa", "tabu", "memetic"):
            for seed in range(1, 6): run(I, m, budget, seed)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--region"); ap.add_argument("--method"); ap.add_argument("--seconds", type=float, default=300)
    ap.add_argument("--seed", type=int, default=1); ap.add_argument("--suite")
    a = ap.parse_args()
    if a.suite == "overnight": suite_overnight()
    else: run(Inst(a.region), a.method, a.seconds, a.seed)
