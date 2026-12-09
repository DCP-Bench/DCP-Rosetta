# Gurobi (Python, gurobipy) — Python, mixed-integer linear programming (with quadratic and general constraints)

## Minimal working example (knapsack)
```python
import gurobipy as gp
from gurobipy import GRB
values, weights, capacity = [6, 10, 12], [1, 2, 3], 5
model = gp.Model()
x = model.addVars(3, vtype=GRB.BINARY, name="x")
model.addConstr(gp.quicksum(weights[i] * x[i] for i in range(3)) <= capacity)
model.setObjective(gp.quicksum(values[i] * x[i] for i in range(3)), GRB.MAXIMIZE)
model.optimize()
print(round(model.ObjVal), [round(x[i].X) for i in range(3)])
```

## API
- **Decision variables:** `model.addVar(lb=0, ub=9, vtype=GRB.INTEGER, name="v")` (`GRB.BINARY`, `GRB.CONTINUOUS`; default `lb=0`, `ub=inf`: give tight bounds, `lb=-GRB.INFINITY` for negatives); `model.addVars(n, m, vtype=..., lb=..., ub=...)` returns a dict indexed `x[i, j]`; `x.sum(i, "*")` and `x.sum("*", j)` sum a slice
- **Logic constraints:** `model.addConstr((b == 1) >> (e <= k))` (b ⇒ constraint; b binary); `model.addGenConstrIndicator(b, False, e <= k)` (b = 0 ⇒); `model.addConstr(r == gp.and_(a, b))`; `gp.or_(a, b)` (r ⇔ ∧ / ∨ of binaries)
- **Arithmetic constraints:** `model.addConstr(e <= k)` with `<=`, `>=`, `==` only (`<` raises `TypeError`, `!=` raises `GurobiError`: use `<= k - 1`); `model.addConstrs((e(i) <= k for i in I), name="c")`; `gp.quicksum(...)`; `gp.LinExpr()` with `e += c * v`; `x * y` (quadratic, allowed); `/ 2` by a constant; no `%`
- **Other constraints:**
  - ordering: `model.addConstr(t == gp.max_([x, y]))`; `gp.min_([x, y])` (variables or constants only)
  - arithmetic: `model.addConstr(d == gp.abs_(z))` (`z` must be a variable, not an expression: define `z == x - y` first)
- **Objectives and solving:** `model.setObjective(e, GRB.MINIMIZE)` or `GRB.MAXIMIZE`; `model.optimize()`; `model.Status == GRB.OPTIMAL`; `model.ObjVal`; `v.X` (floats: `round()` them); `model.Params.MIPGap = 0`, `model.Params.OutputFlag = 0`

## Efficient modelling
First write a correct model. Then make it fast for Gurobi:
- **Linear 0/1:** `y.sum(i, "*") == 1` and `gp.quicksum(c[i, j] * y[i, j] ...)` stay plain linear rows the LP bound uses; `x * y`, `gp.abs_`, `gp.max_`, `gp.and_` are quadratic or general constraints beyond plain LP rows: use them only where no linear form is easy.
- **Tight bounds:** tight `lb`/`ub`; they shrink the LP relaxation and any big-M.
- **Big-M vs indicator:** `(b == 1) >> (e <= k)` needs no `M`; `e <= k + M * (1 - b)` is a plain linear row, so keep `M` as small as the bounds allow.
- **Disaggregated links:** `y[i, j] <= u[j]` per pair is a tighter LP than `y.sum("*", j) <= n * u[j]`.
- **Max objective:** `model.addConstr(m >= x)` per `x`, with `m` bounded.
- **Symmetry:** interchangeable items `x[i] <= x[i + 1] for i in range(n - 1)`.
- **Implied constraints:** totals the LP lacks: `gp.quicksum(cap_vars) >= total_demand`.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://docs.gurobi.com/projects/optimizer/en/current/reference/python.html
