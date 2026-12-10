"""Load an AMPL .dat instance into plain Python structures and run Dijkstra.

Usage:  python load_and_paths.py            (checks Region A)
        python load_and_paths.py path/to/file.dat
Designed to stream the file line by line so it also works for Region B (~1.3M cables).
"""
import heapq
import sys
from pathlib import Path


def load_instance(path):
    """Return dict with edges {(u,v): cost}, adj, w, q, V, F, P, r, Q.

    Handles both supplied layouts: the multi-line tables of regionA/regionB and
    the compact single-line form of tiny.dat, where values share the header line
    and the closing ';' is attached to the last value.
    """
    edges, w, q = {}, {}, {}
    V, F, P = [], [], []
    r = Q = None
    section = None   # 'E', 'w', 'q' while reading a table
    buf = []         # tokens not yet forming a complete record
    width = {"E": 3, "w": 2, "q": 2}

    def take(tokens):
        """Consume whitespace-separated tokens into the table being read."""
        buf.extend(tokens)
        n = width[section]
        full = len(buf) - len(buf) % n
        for i in range(0, full, n):
            if section == "E":
                edges[(int(buf[i]), int(buf[i + 1]))] = float(buf[i + 2])
            elif section == "w":
                w[int(buf[i])] = float(buf[i + 1])
            else:
                q[int(buf[i])] = float(buf[i + 1])
        del buf[:full]

    with open(path) as f:
        for raw in f:
            line = raw.strip()
            if not line or line == "data;":
                continue
            ends_table = line.endswith(";")
            if ends_table:
                line = line[:-1].strip()
            if ":=" in line:
                key, rest = line.split(":=", 1)
                key, rest = key.strip(), rest.strip()
                if key.startswith("set V"):
                    V = [int(t) for t in rest.split()]; section = None; continue
                if key.startswith("set F"):
                    F = [int(t) for t in rest.split()]; section = None; continue
                if key.startswith("set P"):
                    P = [int(t) for t in rest.split()]; section = None; continue
                if key.startswith("param r"):
                    r = int(rest); section = None; continue
                if key.startswith("param Q"):
                    Q = float(rest); section = None; continue
                if key.startswith("param: E") or key.startswith("param E"):
                    section = "E"
                elif key.startswith("param w"):
                    section = "w"
                elif key.startswith("param q"):
                    section = "q"
                else:
                    section = None; continue
                buf.clear()
                if rest:
                    take(rest.split())
                if ends_table:
                    section = None
                continue
            if not line:            # the line was just ';'
                section = None; continue
            if section:
                take(line.split())
            if ends_table:
                section = None
    adj = {v: [] for v in V}
    for (u, v), c in edges.items():
        adj[u].append((v, c))
        adj[v].append((u, c))
    return dict(edges=edges, adj=adj, w=w, q=q, V=V, F=F, P=P, r=r, Q=Q)


def dijkstra(adj, source):
    """Cheapest cable cost from source to every vertex (cables only, no turbine cost)."""
    dist = {source: 0.0}
    heap = [(0.0, source)]
    while heap:
        d, u = heapq.heappop(heap)
        if d > dist.get(u, float("inf")):
            continue
        for v, c in adj[u]:
            nd = d + c
            if nd < dist.get(v, float("inf")):
                dist[v] = nd
                heapq.heappush(heap, (nd, v))
    return dist


def shortest_cost(inst, a, b):
    """Cheapest cable cost from point a to point b."""
    return dijkstra(inst["adj"], a).get(b, float("inf"))


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else here / "datasets" / "regionA" / "regionA.dat"
    inst = load_instance(path)
    print("points:", len(inst["V"]), "| cables:", len(inst["edges"]),
          "| turbines:", len(inst["P"]), "| substations:", len(inst["F"]),
          "| root:", inst["r"], "| quota:", inst["Q"])
    print("total turbine energy:", round(sum(inst["q"].values()), 3))

    # Test: shortest path never costs more than the direct cable, from every source.
    bad = 0
    for s in inst["V"]:
        dist = dijkstra(inst["adj"], s)
        for (u, v), c in inst["edges"].items():
            if u == s and dist[v] > c + 1e-9:
                bad += 1
    print("direct-cable violations:", bad, "(should be 0)")
    print("example: root -> each substation:",
          {f: round(shortest_cost(inst, inst["r"], f), 4) for f in inst["F"]})
