# OR7310 Part B -- minimise landscape impact under a cost budget.
#
# A COPY of quota_steiner_partB.mod. EVERY CONSTRAINT OF THE ORIGINAL MODEL IS
# UNCHANGED and is repeated here verbatim; two things are different:
#
#   * the objective is the landscape impact L alone, not a blend, so the answer
#     does not depend on how cost and impact are scaled against each other;
#   * one constraint is added, Budget, which caps the cost at (1+p) times the
#     proven cost optimum.
#
# Sweeping p traces the cost-premium curve: how much landscape impact a given
# percentage of extra spend can remove. Unlike the weighted-sum formulation it
# reaches points on a non-convex frontier, and each p has a directly readable
# meaning.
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

# --- Part B data (from <region>_landscape.dat) ---
param h {E} >= 0 default 0;          # cable landscape impact: km x scenicness
param s_turbine {P} >= 0 default 0;  # turbine scenicness

# --- the budget ---
param budget >= 0;                   # (1+p) * the proven cost optimum

var x {E} binary;
var z {V} binary;
var forward {E} >= 0;
var reverse {E} >= 0;

minimize Impact:
    sum {(u,v) in E} h[u,v]*x[u,v] + sum {v in P} s_turbine[v]*z[v];

subject to Budget:
    sum {(u,v) in E} c[u,v]*x[u,v] + sum {v in V} w[v]*z[v] <= budget;

# --- constraints: identical to quota_steiner.mod ---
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
