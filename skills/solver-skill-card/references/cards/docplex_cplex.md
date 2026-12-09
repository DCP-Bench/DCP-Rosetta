# DOcplex (Python, CPLEX) — Python, mixed-integer linear programming with indicator and logical constraints

## Minimal working example (knapsack)
```python
from docplex.mp.model import Model
values, weights, capacity = [6, 10, 12], [1, 2, 3], 5
model = Model()
x = model.binary_var_list(3, name="x")
model.add_constraint(model.sum(w * xi for w, xi in zip(weights, x)) <= capacity)
model.maximize(model.sum(v * xi for v, xi in zip(values, x)))
sol = model.solve()
print(round(sol.objective_value), [round(sol[xi]) for xi in x])
```

## API
- **Decision variables:** `model.integer_var(lb=0, ub=9, name="v")` (also `binary_var`, `continuous_var`; default `ub` is infinite: give tight bounds); `model.binary_var_list(n, name="x")`; `model.integer_var_list(n, lb, ub, name="x")`; `model.binary_var_matrix(r, c)` and `model.integer_var_matrix(r, c, lb, ub)` (dict keyed `[i, j]`); `model.binary_var_cube(a, b, c)` (keyed `[i, j, k]`)
- **Logic constraints:** `model.add_indicator(b, e <= k, active_value=1)` (b == active_value ⇒ constraint); `model.add_equivalence(b, e >= k)` (b ⇔ constraint); `model.if_then(c1, c2)`, `model.logical_and(b1, b2)`, `model.logical_or(b1, b2)`, `model.logical_not(b)` (as expressions inside `add_constraint`)
- **Arithmetic constraints:** `model.add_constraint(e <= k, ctname="c")` with `<=`, `>=`, `==`; `model.add_constraints(generator)` (one statement for a whole family); `model.add_range(lo, e, hi)`; `model.sum(iterable)`; `model.dot(vars, coeffs)` (also `model.scal_prod`); `model.abs(e)`, `model.min(a, b)`, `model.max(a, b)` (also over a list)
- **Objectives and solving:** `model.minimize(e)` or `model.maximize(e)`; `sol = model.solve()` returns `None` when infeasible; `sol.objective_value`; `sol[v]` or `v.solution_value` (floats: `round()` them for integers); `model.parameters.timelimit = 60`

## Efficient modelling
First write a correct model. Then make it fast for CPLEX (MILP branch-and-cut):
- **Linear first:** `model.sum`, `model.dot`, `add_constraints(...)` give plain linear rows; `model.abs(e)`, `model.min`/`model.max` add extra variables plus SOS or indicator constraints, so prefer linear forms.
- **Tight bounds:** smallest valid `lb`/`ub` on every `integer_var`; `binary_var_dict` over only the `(i, v)` pairs with `v` in the domain of `i`.
- **Big-M vs indicator:** `add_constraint(s1 + p1 <= s2 + M * (1 - b))` with the smallest valid `M` is an ordinary row; `add_indicator(b, ...)` and `add_equivalence` need no `M` and are written as indicator constraints.
- **One-hot:** `x[i] == model.sum(v * y[i, v] for v in V)` with `model.sum(y[i, v] for v in V) == 1` is a sparse linear link.
- **Symmetry:** interchangeable items `x[i] <= x[i + 1] for i in range(n - 1)`.
- **Implied:** `model.sum(cap) >= total_demand`; makespan `mk >= s + p` per task.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://ibmdecisionoptimization.github.io/docplex-doc/mp/index.html
