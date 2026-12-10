# OR7310 Part B -- cost and landscape impact, blended by alpha.
# A copy of quota_steiner.mod with the landscape data added. EVERY CONSTRAINT
# IS UNCHANGED; only the objective differs.
#
#   alpha = 1  -> pure cost, identical to the baseline model
#   alpha = 0  -> pure landscape impact
#
# The objective is named Blended, not Investment, because its value is no
# longer a cost. project_helpers.export_and_validate checks the objective
# against a recomputed cost and would reject every Part B plan, so Part B
# exports its own plan files and verifies them with check_plan.py instead.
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
param alpha >= 0, <= 1 default 1;    # 1 = cost only, 0 = landscape only

var x {E} binary;
var z {V} binary;
var forward {E} >= 0;
var reverse {E} >= 0;

minimize Blended:
    alpha     * (sum {(u,v) in E} c[u,v]*x[u,v] + sum {v in V} w[v]*z[v])
  + (1-alpha) * (sum {(u,v) in E} h[u,v]*x[u,v] + sum {v in P} s_turbine[v]*z[v]);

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
