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

Docs: https://gitlab.com/nonfiction-software/exact
