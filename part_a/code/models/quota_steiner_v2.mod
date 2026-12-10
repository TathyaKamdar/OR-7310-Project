# OR7310 Part A -- improved formulation.
# Baseline (quota_steiner.mod) plus three valid inequalities. Every added
# constraint is satisfied by at least one optimal solution of the baseline,
# so the optimal objective value is unchanged.
set V ordered;
set E within V cross V;
set F within V;
set P within V;
param r in F;
param c {E} >= 0;
param w {V} >= 0 default 0;
param q {P} >= 0;
param Q >= 0;
param M := card(V)-1;

# Junctions: neither a candidate turbine nor a fixed substation. These carry no
# installation cost and generate no energy, so they are useful only as relays.
set J := V diff P diff F;

# Smallest number of turbines that can possibly meet the quota, computed by the
# driver as a largest-energy-first count. Any feasible solution selects at least
# this many turbines, so the inequality cuts off no feasible point.
param kmin integer >= 0 default 0;

var x {E} binary;
var z {V} binary;
# For stored edge (u,v), forward is u->v and reverse is v->u.
var forward {E} >= 0;
var reverse {E} >= 0;

minimize Investment:
    sum {(u,v) in E} c[u,v]*x[u,v] + sum {v in V} w[v]*z[v];
subject to Fixed {v in F}: z[v] = 1;
subject to EndpointU {(u,v) in E}: x[u,v] <= z[u];
subject to EndpointV {(u,v) in E}: x[u,v] <= z[v];
subject to Capacity {(u,v) in E}:
    forward[u,v] + reverse[u,v] <= M*x[u,v];
subject to Balance {v in V diff {r}}:
    sum {(u,v) in E} (forward[u,v]-reverse[u,v])
  + sum {(v,u) in E} (reverse[v,u]-forward[v,u]) = z[v];
subject to RootBalance:
    sum {(r,u) in E} (forward[r,u]-reverse[r,u])
  + sum {(u,r) in E} (reverse[u,r]-forward[u,r])
    = sum {v in V diff {r}} z[v];
subject to TreeSize: sum {(u,v) in E} x[u,v] = sum {v in V} z[v]-1;
subject to EnergyQuota: sum {v in P} q[v]*z[v] >= Q;

# --- Valid inequalities added on top of the baseline ---

# (1) Knapsack cardinality cut. Meeting the quota needs at least kmin turbines
# even if the kmin most productive ones are chosen, so this holds at every
# feasible point. It gives the LP relaxation an immediate turbine-cost floor,
# which the baseline relaxation does not see.
subject to MinTurbines: sum {v in P} z[v] >= kmin;

# (2) Degree cut. The selected subgraph is a tree on at least |F| >= 2 vertices,
# so every selected vertex has at least one incident selected edge.
subject to Degree {k in V}:
    sum {(k,v) in E} x[k,v] + sum {(u,k) in E} x[u,k] >= z[k];

# (3) Junction leaf cut. A selected junction of degree one is a leaf that carries
# no demand and no energy; deleting it and its edge keeps the solution feasible
# and cannot raise the cost, since w[v]=0 on J and edge costs are nonnegative.
# So some optimal solution gives every selected junction degree at least two.
subject to JunctionDegree {k in J}:
    sum {(k,v) in E} x[k,v] + sum {(u,k) in E} x[u,k] >= 2*z[k];
