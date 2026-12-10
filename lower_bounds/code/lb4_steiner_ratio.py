"""LB4: Steiner-ratio lower bound for the quota Steiner tree (OR 7310 project).

Idea. The cable costs are exact straight-line distances in a plane: every cable between two non-substation
vertices costs 1.3 M EUR per km, and every cable that ends at a substation costs 2.8 M EUR plus 1.3 per km.
For points in the plane, any connecting network (with any extra branching points, such as junctions) is
at least RHO = 0.824 times as long as their minimum spanning tree (Chung and Graham, 1985). Hence, for every
feasible plan building turbine set S:

    cost  >=  w(S) + RHO * MST_d(S + {r}) + 2.8

where d is the straight-line cable cost (1.3 per km, no substation charge), all substations are contracted
into the root r (they are linked for free), and 2.8 is the substation charge that every plan pays at least
once. LB4 is the minimum of the right-hand side over all quota-feasible S. It is solved with Peng's LB3 MILP
(LB3_MOD in lower_bounds.py), with d instead of shortest-path costs and RHO instead of beta, plus 2.8.

Before solving, the script checks the geometry the bound relies on: it rebuilds planar coordinates for all
vertices from the cost matrix and verifies EVERY cable cost against them. If the check fails, it stops.

Usage (place next to Peng's lower_bounds.py):
    python lb4_steiner_ratio.py <datasets folder> [--cases regionA regionB] [--time-limit S] [--threads N]
Writes results/<case>_lb4.json next to this script.
"""
import argparse, json, sys, time
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from lower_bounds import read_instance, lb3_bound        # Peng's code, unchanged

RHO = 0.824          # Chung & Graham (1985): Euclidean Steiner ratio is at least 0.824
PER_KM = 1.3         # M EUR per km of cable
SUB = 2.8            # fixed charge of a cable that ends at a substation


def planar_check(inst):
    """Rebuild coordinates (km) from the costs and verify every cable. Returns (coords, max_error_MEUR)."""
    V = np.array(inst['V']); F = np.array(sorted(inst['F']))
    lut = np.full(V.max() + 1, -1); lut[V] = np.arange(len(V))
    isF = np.zeros(len(V), bool); isF[lut[F]] = True
    ns = np.flatnonzero(~isF)                                  # indices of non-substation vertices
    pos = np.full(len(V), -1); pos[ns] = np.arange(len(ns))
    u, v, c = lut[inst['u']], lut[inst['v']], inst['c']
    both = ~isF[u] & ~isF[v]
    n = len(ns); D = np.full((n, n), np.nan); np.fill_diagonal(D, 0.0)
    D[pos[u[both]], pos[v[both]]] = c[both] / PER_KM; D[pos[v[both]], pos[u[both]]] = c[both] / PER_KM
    assert not np.isnan(D).any(), 'graph between non-substation vertices is not complete'
    J = np.eye(n) - 1.0 / n                                    # classical multidimensional scaling
    B = -0.5 * J @ (D ** 2) @ J
    vals, vecs = np.linalg.eigh(B)
    top = np.argsort(vals)[::-1][:2]
    X = np.zeros((len(V), 2)); X[ns] = vecs[:, top] * np.sqrt(np.maximum(vals[top], 0))
    for f in lut[F]:                                           # substations: linear least squares
        m = ((u == f) & ~isF[v]) | ((v == f) & ~isF[u])
        other = np.where(u[m] == f, v[m], u[m]); d = (c[m] - SUB) / PER_KM
        P0 = X[other]
        A = 2 * (P0[1:] - P0[0]); rhs = (P0[1:] ** 2).sum(1) - (P0[0] ** 2).sum() - d[1:] ** 2 + d[0] ** 2
        X[f] = np.linalg.lstsq(A, rhs, rcond=None)[0]
    km = np.linalg.norm(X[u] - X[v], axis=1)                   # verify every cable
    model = np.where(isF[u] & isF[v], 0.0, PER_KM * km + SUB * (isF[u] ^ isF[v]))
    worst = float(np.abs(model - c).max())
    coords = {int(V[k]): X[k] for k in range(len(V))}
    return coords, worst


def straight_line_closure(inst, coords):
    """W = [r] + P and the straight-line cable cost d (no substation charge), substations contracted into r."""
    F, r = list(inst['F']), inst['r']
    W = [r] + list(inst['P'])
    n = len(W); D = np.zeros((n, n))
    for a in range(n):
        for b in range(a + 1, n):
            i, j = W[a], W[b]
            if i == r:
                km = min(np.linalg.norm(coords[j] - coords[f]) for f in F)
            else:
                km = np.linalg.norm(coords[i] - coords[j])
            D[a, b] = D[b, a] = PER_KM * km
    return W, D


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('datasets'); ap.add_argument('--cases', nargs='+', default=['regionA', 'regionB'])
    ap.add_argument('--time-limit', type=float, default=None); ap.add_argument('--threads', type=int, default=None)
    args = ap.parse_args()
    out = HERE / 'results'; out.mkdir(exist_ok=True)
    for case in args.cases:
        t0 = time.perf_counter()
        inst = read_instance(Path(args.datasets) / case / f'{case}.dat')
        coords, worst = planar_check(inst)
        check_s = time.perf_counter() - t0
        print(f'{case}: planar check, largest cable-cost error {worst:.2e} M EUR ({check_s:.1f} s)')
        if worst > 1e-5:
            sys.exit(f'{case}: costs are not exact straight-line distances; LB4 would not be valid. Stopping.')
        W, D = straight_line_closure(inst, coords)
        res = lb3_bound(inst, W, D, RHO, args.threads, args.time_limit)
        lb4 = None if res['certified_bound'] is None else res['certified_bound'] + SUB
        report = dict(case=case, bound='LB4 (Steiner ratio 0.824)', certified_bound=lb4,
                      milp_bound=res['certified_bound'], milp_incumbent=res['incumbent'], status=res['status'],
                      solver_seconds=res['solver_seconds'], build_seconds=res['build_seconds'],
                      planar_check_max_error=worst, planar_check_seconds=check_s,
                      selected=res['selected'], rho=RHO, substation_charge=SUB)
        (out / f'{case}_lb4.json').write_text(json.dumps(report, indent=2))
        shown = 'none (no bound returned)' if lb4 is None else f'{lb4:.6f}'
        print(f'{case}: LB4 = {shown}  (MILP status {res["status"]}, solver {res["solver_seconds"]:.1f} s, '
              f'{len(res["selected"])} turbines)')


if __name__ == '__main__':
    main()
