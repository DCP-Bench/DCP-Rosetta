# SCIP (Python, PySCIPOpt) — Python, mixed-integer (non)linear programming with constraint handlers

## Minimal working example (knapsack)
```python
from pyscipopt import Model, quicksum
values, weights, capacity = [6, 10, 12], [1, 2, 3], 5
model = Model()
model.hideOutput()
x = [model.addVar(vtype="B", name=f"x{i}") for i in range(3)]
model.addCons(quicksum(w * xi for w, xi in zip(weights, x)) <= capacity)
model.setObjective(quicksum(v * xi for v, xi in zip(values, x)), "maximize")
model.optimize()
print(round(model.getObjVal()), [round(model.getVal(xi)) for xi in x])
```

## API
- **Decision variables:** `model.addVar(vtype="I", lb=0, ub=9, name="v")` (`"B"` binary, `"C"` continuous; default `ub` is infinite: give tight bounds; `lb=None` for no lower bound); arrays: lists or dicts `x[i, j]`
- **Logic constraints:** `model.addConsAnd(bs, r)` (r ⇔ ∧bs); `model.addConsOr(bs, r)` (r ⇔ ∨bs); `model.addConsXor(bs, True)`; `model.addConsIndicator(e <= k, b)` (b ⇒ e ≤ k; also `>=`)
- **Arithmetic constraints:** `model.addCons(e <= k)` with `<=`, `>=`, `==` only (`<`, `>`, `!=` raise `NotImplementedError`: use `<= k - 1` or a binary); `quicksum(...)`; `x * y` (nonlinear allowed); `abs(e)`
- **Objectives and solving:** `model.setObjective(e, "minimize")` or `"maximize"` (linear); `model.optimize()`; `model.getStatus()` (`"optimal"`); `model.getVal(v)` and `model.getObjVal()` return floats: `round()` them

Docs: https://pyscipopt.readthedocs.io/
