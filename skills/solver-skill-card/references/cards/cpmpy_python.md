# CPMpy (Python) — Python, constraint modelling library over numpy arrays (OR-Tools and other back-ends)

## Minimal working example (knapsack)
```python
import cpmpy as cp
import numpy as np
values, weights, capacity = np.array([6, 10, 12]), np.array([1, 2, 3]), 5
x = cp.boolvar(shape=3, name="x")
model = cp.Model()
model.add(cp.sum(weights * x) <= capacity)
model.maximize(cp.sum(values * x))
model.solve()
print(model.objective_value(), x.value())
```

## API
- **Decision variables:** `cp.intvar(lb, ub, shape=(n,), name="x")`; `cp.boolvar(shape=(n,), name="b")`; `shape=(n, m)` gives a numpy-style array: `x[i, j]`, `x[:, j]`; no `shape`, or `shape=1`, gives one variable that cannot be indexed, so write `shape=(n,)` when n may be 1
- **Logic constraints:** `&`, `|`, `~` (not Python `and`/`or`/`not`; parenthesise comparisons: `(x > 2) & (y < 8)`); `a.implies(b)`; `b == (x > 3)` (reification); `cp.any(bs)`; `cp.all(bs)`
- **Arithmetic constraints:** `==`, `!=`, `<`, `<=`, `>`, `>=`; `cp.sum(xs)`; `cp.sum(w * x)` (w a numpy array); `x * y`; `x // k`; `x % k`; `cp.abs(e)`; `cp.max(xs)`; `cp.min(xs)`
- **Other constraints:**
  - counting: `cp.AllDifferent(xs)`; `cp.Count(xs, v)`; `cp.GlobalCardinalityCount(xs, vals, cnts)`; `cp.NValue(xs)`
  - indexing/extensional: `cp.cpm_array(arr)[idx]` (element, 0-based); `cp.Table(xs, rows)`; `cp.Regular(xs, [(q, v, q2), ...], start, accepting)`
  - ordering: `cp.Increasing(xs)`; `cp.LexLessEq(xs, ys)`
  - graph: `cp.Circuit(succ)` (0-based)
  - scheduling: `cp.Cumulative(start, duration, end, demand=d, capacity=c)`; `cp.NoOverlap(start, duration, end)` (`end` variables; without them, variable durations crash CPMpy 1.0.0 when solving)
- **Objectives and solving:** `model.minimize(e)` / `model.maximize(e)`; `model.solve()` (True if a solution); `x.value()`; `model.objective_value()`

## Efficient modelling
First write a correct model. Then make it fast for OR-Tools CP-SAT:
- **Native globals:** `cp.AllDifferent`, `cp.Circuit(succ)`, `cp.NoOverlap(start, dur, end)`, `cp.Cumulative(start, dur, end, demand=d, capacity=c)`, `cp.Inverse`, `cp.Table`, `cp.Regular` each post one native CP-SAT call; never replace them by pairwise reified `|` or `->`.
- **Linear 0/1:** an assignment as a boolean matrix with `cp.sum(row) == 1` and costs as `cp.sum(w * x)` are linear, used by CP-SAT's LP relaxation; `x * y`, `//`, `%`, `abs` of variables become separate constraints on auxiliary variables.
- **Tight domains:** the tightest valid bounds in `cp.intvar(lb, ub)`, also for start, end and objective; `cp.InDomain(succ[i], nbrs)`.
- **Symmetry:** only items identical in data and role: `cp.Increasing(xs)`, `cp.LexLessEq(row_a, row_b)`.
- **Implied constraints:** redundant totals: `cp.sum(bs) == k` over a partition, Σ capacity ≥ Σ demand.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://cpmpy.readthedocs.io/
