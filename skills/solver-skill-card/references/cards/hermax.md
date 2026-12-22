# hermax (Python) — Python, MaxSAT modelling over Booleans and bounded integers (CNF/pseudo-Boolean encodings)

## Minimal working example (knapsack)
```python
from hermax.model import Model
def knapsack(values, weights, capacity):
    m = Model()
    x = m.bool_vector("x", len(values))
    value = sum(v * xi for v, xi in zip(values, x))
    m &= sum(w * xi for w, xi in zip(weights, x)) <= capacity
    m.obj += -value
    return m, value, x
m, value, x = knapsack([6, 10, 12], [1, 2, 3], 5)
r = m.solve()
print(r[value], [r[xi] for xi in x])
```

## API
- **Decision variables:** `m.int(name, lb, ub)`; `m.bool()`; `m.int_vector(name, n, lb, ub)`; `m.bool_vector(name, n)`; `m.int_matrix(name, rows, cols, lb, ub)`; `m.bool_matrix(name, rows, cols)` (`x[i][j]`, `x.row(i)`, `x.col(j)`)
- **Logic constraints:** `~a`; `a | b` (Literals only: `x == v` is a Literal, `x <= y` is not); `m &= a & b` (not nestable); `a.implies(b)`; `c.iff(b)` (b ⇔ c); `m &= c.only_if(b)` (b ⇒ c; `b` must be a Literal: a Boolean, `~b`, `x == v`, `x <= k`; a conjunction `b1 & b2` raises `TypeError`, so make a Boolean `a` with `m &= a.implies(b1)`, `m &= a.implies(b2)`, `m &= (a | ~b1 | ~b2)`; a bare call posts nothing)
- **Arithmetic constraints:** `m &= e` with `==`, `!=`, `<`, `<=`, `>`, `>=` on linear sums `sum(k * x[i] for i in ...)` (constant `k` only); `m.product(x, y)` → IntVar x·y (also a Boolean times an integer); `m.abs(e)` → IntVar (or `abs(e)`); `m.max(xs, name=...)`; `m.min(xs, name=...)`; `m.modulo(x, k)`
- **Other constraints:**
  - counting: `m &= xs.all_different()`; `m &= bs.exactly_one()`; `m &= bs.at_most_one()` (a bare call posts nothing)
  - indexing/extensional: `m &= m.table([x, y], allowed=rows)`
  - ordering: `m &= xs.increasing()`
  - scheduling: `m &= m.no_overlap(starts, durations)`; `m &= m.cumulative(starts, durations, demands, capacity)` (durations, demands: ints or IntVars; a bare call posts nothing)
- **Objectives and solving:** `m.obj += e` (minimised; maximise with `-e`); `r = m.solve(time_limit=None)`; `r.ok`; `r.status`; `r[x]`, `r[e]`

## Efficient modelling
Once the model is correct, these often help hermax (SAT/MaxSAT):
- **Domains:** `m.int(name, lb, ub)` has one literal per value below 64 values and a binary encoding from 64 on (`m.set_integer_binary_threshold(k)` moves the switch); windows from the data keep either small.
- **Booleans for choices:** `m.bool_matrix` with `row.exactly_one()` and `m.obj += sum(w * xi ...)` give one literal per option and weighted soft clauses.
- **Built-in globals:** `xs.all_different()`, `m.table([x, y], allowed=rows)`, `m.cumulative(starts, durs, dems, cap)` pick their encoding from the sizes, usually smaller than pairwise `|` clauses.
- **Conditional constraints:** `m &= (s[i] + p[i] <= s[j]).only_if(b)` holds when `b` does, without big-M terms; for optional tasks, one option is a presence Boolean per task (and machine) used as the `only_if` condition of the ordering of each pair.
- **Symmetry:** for items identical in data and role: `m &= xs.increasing()`.
- **Implied constraints:** `m &= sum(cap) >= total_demand`; Booleans for just the pairs that can occur keep the encoding small.

Docs: https://hermax.readthedocs.io/en/latest/
