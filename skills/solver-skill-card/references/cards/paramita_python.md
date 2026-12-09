# Paramita (Python) — Python, Boolean modelling compiled to CNF / weighted CNF for SAT and MaxSAT solvers

## Minimal working example (knapsack)
```python
from paramita.containers import WcnfFormula
from paramita.modelling import Bool, DimacsVariablePool, add_to_weighted_container, evaluate, to_cnf
from paramita.solvers import MaxSatSolver
values, weights, capacity = [6, 10, 12], [1, 2, 3], 5
x = [Bool(f"x{i}") for i in range(len(values))]
profit = sum(v * xi for v, xi in zip(values, x))
subject_to = sum(w * xi for w, xi in zip(weights, x)) <= capacity
formula, pool = WcnfFormula(), DimacsVariablePool()
add_to_weighted_container(profit, subject_to, to_cnf, formula, pool)
solver = MaxSatSolver.from_name("EvalMaxSAT2022")
solver.add_clauses(formula.hard_clauses())
for weight, clause in formula.soft_clauses():
    solver.add_clause(clause, weight)
solver.solve()
truth = {pool.decode_literal(abs(lit)).name: lit > 0 for lit in solver.model()}
print(evaluate(profit, truth), [evaluate(xi, truth) for xi in x])
```

## API
- **Decision variables:** `Bool(name)` (Booleans only); an integer is an expression over Bools, built once and reused: one-hot `sum(k * y[k] ...)` with `sum(y) == 1`, or bits `lo + sum(2 ** q * b[q] ...)` with `<= hi`; such expressions add, subtract and compare like sums
- **Logic constraints:** `~a`; `a & b`; `a | b`; `And(cs)`; `Or(cs)`; `If(a, c)` (a ⇒ c); `Iff(a, b)`
- **Arithmetic constraints:** `sum(w * b ...)` with `==`, `<=`, `<`, `>=`, `>` (constant `w` only)
- **Objectives and solving:** `subject_to &= c` (conjoin constraints); `add_to_weighted_container(obj, subject_to, to_cnf, formula, pool)` (maximises `obj`; minimise with `-obj`); satisfaction: `CnfFormula()`, `add_to_container(subject_to, to_cnf, formula, pool)`, `SatSolver.from_name("Cadical300")`, `solver.add_clauses(formula.clauses())`; `solver.solve()`; `evaluate(e, truth)`

## Efficient modelling
Once the model is correct, these often help the SAT/MaxSAT solver behind Paramita's CNF:
- **Bool count:** every `Bool` is a SAT variable and every `sum(w * b) <= k` becomes clauses; combinations no feasible solution uses can be left out.
- **Domains:** few values one-hot, `sum(y) == 1` (`== used` if optional); a long range (a day's times) as bits, enough of them, `<= hi`, each window from the data.
- **Cardinality form:** all-different as `sum(g[i][k] for i in I) <= 1` per value, each item `sum(g[i]) == 1`; a rank as order bits `ge[i][k]` with `If(ge[i][k + 1], ge[i][k])`, often smaller than a position-by-item grid.
- **Products:** `Iff(p, And([a, b]))` once, then weight `p` in sums.
- **Objective size:** `sum(c * b)` over choice `Bool`s; zero weights add nothing.
- **Symmetry:** for objects identical in data and role (not slots the problem orders in time): `r[a] <= r[b]`.
- **Implied:** totals such as `sum(cap_chosen) >= total_demand`.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://codeberg.org/paramita/paramita-plugins
