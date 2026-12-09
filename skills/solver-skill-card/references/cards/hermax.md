# hermax (Python) — Python, MaxSAT modelling over Booleans and bounded integers (CNF/pseudo-Boolean encodings)

## Minimal working example (knapsack)
```python
from hermax.model import Model
values, weights, capacity = [6, 10, 12], [1, 2, 3], 5
m = Model()
x = m.bool_vector("x", len(values))
value = sum(v * xi for v, xi in zip(values, x))
m &= sum(w * xi for w, xi in zip(weights, x)) <= capacity
m.obj += -value
r = m.solve()
print(r[value], [r[xi] for xi in x])
```

## API
- **Decision variables:** `m.int(name, lb, ub)`; `m.bool()`; `m.int_vector(name, n, lb, ub)`; `m.bool_vector(name, n)`; `m.int_matrix(name, rows, cols, lb, ub)`; `m.bool_matrix(name, rows, cols)` (`x[i][j]`, `x.row(i)`, `x.col(j)`)
- **Logic constraints:** `~a`; `a | b` (Literals only: `x == v` is a Literal, `x <= y` is not); `m &= a & b` (not nestable); `a.implies(b)`; `c.iff(b)` (b ⇔ c); `m &= c.only_if(b)` (b ⇒ c; a bare call posts nothing)
- **Arithmetic constraints:** `m &= e` with `==`, `!=`, `<`, `<=`, `>`, `>=` on linear sums `sum(k * x[i] for i in ...)` (constant `k` only); `m.max(xs, name=...)`; `m.min(xs, name=...)`; `m.modulo(x, k)`
- **Other constraints:**
  - counting: `m &= xs.all_different()`; `m &= bs.exactly_one()`; `m &= bs.at_most_one()` (a bare call posts nothing)
  - indexing/extensional: `m &= m.table([x, y], allowed=rows)`
  - ordering: `m &= xs.increasing()`
  - scheduling: `m &= m.cumulative(starts, durations, demands, capacity)`
- **Objectives and solving:** `m.obj += e` (minimised; maximise with `-e`); `r = m.solve(time_limit=None)`; `r.ok`; `r.status`; `r[x]`, `r[e]`

## Efficient modelling
First write a correct model. Then make it fast for hermax (SAT/MaxSAT):
- **Tight domains:** `m.int(name, lb, ub)` is ladder-encoded, one literal per value (50 times over a day in seconds: 4M); give each its window from the data, tight objective bounds; never coarsen time.
- **Booleans for choices:** `m.bool_matrix` with `row.exactly_one()` and `m.obj += sum(w * xi ...)` give one literal per option and weighted soft clauses.
- **Built-in globals:** `xs.all_different()`, `m.table([x, y], allowed=rows)`, `m.cumulative(starts, durs, dems, cap)` pick their encoding from the sizes; do not rebuild them from pairwise `|` clauses.
- **Conditional constraints:** `m &= (s[i] + p[i] <= s[j]).only_if(b)` holds only when `b` does, without big-M terms.
- **Symmetry:** only items identical in data and role: `m &= xs.increasing()`.
- **Implied constraints:** `m &= sum(cap) >= total_demand`; Booleans only for pairs that can occur.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://hermax.readthedocs.io/en/latest/
