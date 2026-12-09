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

## Efficient modelling
First write a correct model. Then make it fast for SCIP:
- **Linear first:** `quicksum` constraints and a linear objective use SCIP's linear constraint handler; `x * y` or `abs(e)` of variables are nonlinear expression constraints.
- **Tight bounds:** tightest `lb`/`ub` on every `addVar` (also objective): infinite bounds loosen big-M.
- **Native handlers:** `addConsCumulative(starts, durations, demands, capacity)`, `addConsAnd`, `addConsOr`, `addConsSOS1([b1, b2])` are each handled by their own SCIP constraint handler.
- **Conditionals:** `addConsIndicator(e <= k, b)` instead of a hand-picked big-M; if writing big-M, use the smallest valid constant.
- **Minimax objective:** bounded `z` with `addCons(z >= expr_i)` per item, then `setObjective(z, "minimize")`.
- **Symmetry:** only items identical in data and role: `addCons(o[i] <= o[i + 1])`.
- **Implied constraints:** totals the LP cannot infer, `quicksum(cap) >= total_demand`.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://pyscipopt.readthedocs.io/
