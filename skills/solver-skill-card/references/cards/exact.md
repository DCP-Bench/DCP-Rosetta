# Exact (Python) — Python, integer linear (pseudo-Boolean) solver with multiplication constraints

## Minimal working example (knapsack)
```python
from exact import Exact
values, weights, capacity = [6, 10, 12], [1, 2, 3], 5
solver = Exact()
x = [f"x{i}" for i in range(len(values))]
for v in x:
    solver.addVariable(v, 0, 1)
solver.addConstraint(list(zip(weights, x)), False, 0, True, capacity)
solver.setObjective(list(zip(values, x)), minimize=False)
solver.runFull()
print(solver.getBestSoFar(), solver.getLastSolutionFor(x))
```

## API
- **Decision variables:** `solver.addVariable(name, lb, ub)` (variables are string names; Boolean: `lb=0, ub=1`); arrays: lists of names, `[f"x{i}" for i in range(n)]`; `solver.fix(name, value)`
- **Logic constraints:** `solver.addReification(h, True, terms, k)` (h ⇔ Σ ≥ k; `False`: h ⇔ Σ < k); `solver.addLeftReification(h, True, terms, k)` (Σ ≥ k ⇒ h); `solver.addRightReification(h, True, terms, k)` (h ⇒ Σ ≥ k)
- **Arithmetic constraints:** `solver.addConstraint(terms, use_lb, lb, use_ub, ub)` with `terms = [(coef, name), ...]` (lb ≤ Σ ≤ ub; = when lb = ub); `solver.addMultiplication([a, b], True, z, True, z)` (z = a·b, z a variable name)
- **Objectives and solving:** `solver.setObjective(terms, minimize=True, offset=0)` (linear); `solver.runFull()`; `solver.hasSolution()` (`runFull` returns "UNSAT" also after proving the optimum); `solver.getBestSoFar()`; `solver.getLastSolutionFor(names)`

## Efficient modelling
First write a correct model. Then make it fast for Exact (pseudo-Boolean solver):
- **Linear constraints:** one `addConstraint(terms, ...)` over all its terms is added as one pseudo-Boolean constraint (per bound); bound all variables.
- **Encoding:** `addVariable(n, lb, ub, "log")` (default) uses about log2(range) bit variables; `"order"` and `"onehot"` use one per value, for small domains.
- **Products:** `addMultiplication([a, b], True, z, True, z)` creates one auxiliary per product of encoding bits, so keep domains small, or split on few values of `b` as one-hot `yb_v`.
- **One-way reification:** `addRightReification` / `addLeftReification` add one direction (head implies constraint, or constraint implies head), `addReification` both.
- **Symmetry:** order interchangeable objects: `addConstraint([(1, b), (-1, a)], True, 0, False, 0)`.
- **Implied constraints:** add redundant totals: `addConstraint([(1, u_i) ...], True, demand, False, 0)`.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://gitlab.com/nonfiction-software/exact
