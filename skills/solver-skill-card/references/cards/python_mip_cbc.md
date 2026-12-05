# Python-MIP with CBC (Python) — Python, mixed-integer linear programming (CBC branch and cut)

## Minimal working example (knapsack)
```python
import mip
values, weights, capacity = [6, 10, 12], [1, 2, 3], 5
model = mip.Model(sense=mip.MAXIMIZE, solver_name="CBC")
model.verbose = 0
x = [model.add_var(name=f"x{i}", var_type=mip.BINARY) for i in range(3)]
model.add_constr(mip.xsum(w * xi for w, xi in zip(weights, x)) <= capacity)
model.objective = mip.xsum(v * xi for v, xi in zip(values, x))
model.optimize()
print(round(model.objective_value), [round(xi.x) for xi in x])
```

## API
- **Decision variables:** `model.add_var(name="v", lb=0, ub=9, var_type=mip.INTEGER)` (`mip.BINARY`, `mip.CONTINUOUS` default; default `ub` is infinite: give tight bounds); arrays: lists or dicts `y[i, j]`
- **Arithmetic constraints:** `model.add_constr(e <= k, name="c")` with `<=`, `>=`, `==` only (`<`, `>`, `!=` unsupported); `mip.xsum(terms)` (use instead of `sum`); `mip.LinExpr()` with `e += 2 * v`, `e.add_const(3)`; products of variables are not allowed
- **Objectives and solving:** `model.objective = e` (direction from `mip.Model(sense=mip.MINIMIZE or mip.MAXIMIZE)`, constant included); no objective for satisfaction; `model.optimize()` returns a status, `mip.OptimizationStatus.OPTIMAL`; `v.x` and `model.objective_value` are floats: `round()` them; `model.verbose = 0`; `model.max_mip_gap = 0` (default stops within 0.01% of optimum)

Docs: https://python-mip.readthedocs.io/
