# CP Optimizer (Python, docplex.cp) — Python, constraint programming solver with interval variables for scheduling

## Minimal working example (knapsack)
```python
from docplex.cp.model import *
values, weights, capacity = [6, 10, 12], [1, 2, 3], 5
model = CpoModel()
x = binary_var_list(3, "x")
model.add(sum(w * xi for w, xi in zip(weights, x)) <= capacity)
model.add(maximize(sum(v * xi for v, xi in zip(values, x))))
sol = model.solve(LogVerbosity="Quiet")
print(sol.get_objective_value(), [sol[xi] for xi in x])
```

## API
- **Decision variables:** `integer_var(lb, ub, "x")`; `integer_var(domain=(1, 4, 7), name="x")`; `integer_var_list(n, lb, ub, "x")`; `integer_var_dict(keys, lb, ub, "x")`; `binary_var("b")`, `binary_var_list(n, "b")` (0/1 integers, not Booleans); `interval_var(start=(lo, hi), end=(lo, hi), size=d, optional=True, name="t")` (also `length=`); `interval_var_list(n, size=d, name="t")`; `sequence_var(intervals, types=ids)`
- **Logic constraints:** `(x > 2) & (y < 8)`, `|`, `~` (operands are comparisons in parentheses; a bare `binary_var` raises: write `b == 1`); `logical_and(c1, c2)`; `logical_or(c1, c2)` (two arguments, or one list); `logical_not(c)`; `if_then(c1, c2)` (c1 ⇒ c2); `b == (x > 3)` (b ⇔ comparison); `presence_of(iv)`; `conditional(c, a, b)`; comparisons count as 0/1 in sums: `sum(x[i] > 1 for i in ...)`
- **Arithmetic constraints:** `model.add(e1 <op> e2)` with `==`, `!=`, `<=`, `<`, `>=`, `>`; `+`, `-`, `*`, `x // k`, `x % k` (on variables they truncate toward zero), `x ** 2`; `abs(e)`, `min(a, b)`, `max(list)`, `sum(list)` (the star import makes these CP-aware; Python's own `abs(expr)` raises); `scal_prod(coeffs, xs)`
- **Other constraints:**
  - counting: `all_diff(xs)`; `count(xs, v)` (expression); `distribute(counts, xs, values)`; `pack(loads, where, sizes)` (loads[b] = Σ sizes[i] with where[i] == b)
  - indexing/extensional: `element(array, idx)` (0-based, array of constants or variables, expression; a Python list indexed by a variable fails); `allowed_assignments(xs, tuples)`; `forbidden_assignments(xs, tuples)`; `inverse(f, g)`
  - ordering: `lexicographic(xs, ys)`; `strict_lexicographic(xs, ys)`
  - graph: `sub_circuit(succ)` (0-based; `succ[i] == i` skips node i: add `succ[i] != i` for a full circuit)
  - scheduling: `start_of(iv)`, `end_of(iv)`, `size_of(iv)`, `length_of(iv)` (optional 2nd argument: value when absent); `end_before_start(a, b, delay)`, `start_before_start`, `end_at_start`; `no_overlap(intervals_or_seq)`; `sum(pulse(iv, h) for ...) <= cap` (cumulative); `span(iv, parts)`; `alternative(iv, options)`; `previous(seq, a, b)`, `first(seq, a)`, `last(seq, a)`
- **Objectives and solving:** `model.add(minimize(e))` / `model.add(maximize(e))` (none: satisfaction); `sol = model.solve(TimeLimit=60, Workers=4, LogVerbosity="Quiet")` (the search log goes to stdout unless Quiet); `sol.get_solve_status()` (`"Optimal"`, `"Feasible"`, `"Infeasible"`, `"Unknown"`; a satisfaction solve says `"Feasible"`); `sol.is_solution()`; `sol.get_objective_value()`; `sol[v]` (None without a solution; an interval gives `IntervalVarValue(start, end, size)`, `()` if absent; a variable no constraint mentions raises `KeyError`)

## Efficient modelling
Once the model is correct, these often help CP Optimizer (propagation and search):
- **Globals:** `all_diff(xs)`, `sub_circuit(succ)`, `element(a, i)`, `allowed_assignments(xs, rows)`, one constraint each.
- **Intervals:** `interval_var(size=d)`, `end_before_start(a, b)`, one `no_overlap(ivs)` per resource, `sum(pulse(a, h) ...) <= cap`: usually stronger than pairwise disjunctions on start times.
- **Alternatives:** `interval_var(optional=True)` per machine with `alternative(job, opts)`.
- **Tight domains:** `integer_var(lb, ub)`, `interval_var(start=(lo, hi), end=(lo, hi), size=d)`.
- **Implied:** `pack(loads, where, sizes)`; with per-bin `sum(s * (w[i] == b))` loads, `sum(loads) == sum(sizes)`.
- **Symmetry:** for interchangeable items `x[i] <= x[i + 1]`; for identical rows `lexicographic(row_a, row_b)`.
- **Search:** `model.set_search_phases([search_phase(xs, select_smallest(domain_size()), select_smallest(value()))])`.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://ibmdecisionoptimization.github.io/docplex-doc/cp/index.html
