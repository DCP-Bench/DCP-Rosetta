# PuLP with CBC (Python) — Python, mixed-integer linear programming (LP/MIP modeller)

## Minimal working example (knapsack)
```python
import pulp
values, weights, capacity = [6, 10, 12], [1, 2, 3], 5
prob = pulp.LpProblem("knapsack", pulp.LpMaximize)
x = [pulp.LpVariable(f"x{i}", cat="Binary") for i in range(3)]
prob += pulp.lpSum(w * xi for w, xi in zip(weights, x)) <= capacity
prob += pulp.lpSum(v * xi for v, xi in zip(values, x))
prob.solve(pulp.PULP_CBC_CMD(msg=False))
print(round(pulp.value(prob.objective)), [round(pulp.value(xi)) for xi in x])
```

## API
- **Decision variables:** `pulp.LpVariable("v", 0, 9, cat="Integer")` (`cat="Binary"` ignores bounds, `"Continuous"` is the default; bounds default to unbounded: give tight ones; keywords `lowBound=`, `upBound=`); `pulp.LpVariable.dicts("y", (range(n), range(m)), cat="Binary")` gives `y[i][j]`, one index list gives `y[i]`
- **Arithmetic constraints:** `prob += expr <= k` with `<=`, `>=`, `==` only; `prob += (expr <= k, "name")`; `prob.addConstraint(expr <= k)`; `pulp.lpSum(terms)`; `pulp.lpDot(coeffs, vars)`; linear only (no `x * y`, `abs`, `min`, `max`, `%`); `a < b` raises `TypeError` and `a != b` silently adds nothing: use `<= b - 1` or a binary
- **Objectives and solving:** `prob += expr` (a bare expression is the objective; `pulp.LpMinimize` or `pulp.LpMaximize` in `LpProblem`; none means feasibility); `prob.solve(pulp.PULP_CBC_CMD(msg=False, timeLimit=60))` returns the status code; `pulp.LpStatus[prob.status]` (`"Optimal"`, `"Infeasible"`); `pulp.value(expr_or_var)` or `v.varValue` return floats: `round()` them

## Efficient modelling
First write a correct model. Then make it fast for CBC (LP-based branch and cut):
- **Tight bounds:** tightest `lowBound`/`upBound` on every `LpVariable`; each big-M as small as valid: a large M weakens CBC's LP relaxation.
- **Disaggregate links:** `y[i][j] <= z[j]` per pair instead of `lpSum(y[i][j] for i in I) <= n * z[j]`: stronger LP bound.
- **Linear 0/1:** `lpSum(y[i][k] for k in K) == 1` and costs `lpSum(c[i][k] * y[i][k] ...)` are plain linear rows; AND as `z <= a`, `z <= b`, `z >= a + b - 1`.
- **Disjunctions:** one binary `b` per pair, `s1 + p1 <= s2 + M * (1 - b)`, M a valid horizon bound.
- **One-sided rows:** when `m` and `d` are minimised, `m = max(xs)`: `m >= x` per `x`; `d = |a - b|`: `d >= a - b`, `d >= b - a`, no binaries.
- **Symmetry:** `x[i] <= x[i + 1]` for interchangeable objects cuts equal branches.
- **Size:** binaries only for pairs and values that can occur; implied totals `lpSum(capacity) >= total_demand`.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://coin-or.github.io/pulp/
