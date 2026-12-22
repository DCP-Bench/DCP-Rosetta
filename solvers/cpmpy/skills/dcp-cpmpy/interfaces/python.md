# CPMpy (Python) — Python, constraint modelling library over numpy arrays (OR-Tools and other back-ends)

## Minimal working example (knapsack)
```python
import cpmpy as cp
import numpy as np
def knapsack(values, weights, capacity):
    x = cp.boolvar(shape=len(values), name="x")
    model = cp.Model()
    model.add(cp.sum(np.array(weights) * x) <= capacity)
    model.maximize(cp.sum(np.array(values) * x))
    return model, x
model, x = knapsack([6, 10, 12], [1, 2, 3], 5)
model.solve()
print(model.objective_value(), x.value())
```

## API
- **Decision variables:** `cp.intvar(lb, ub, shape=(n,), name="x")`; `cp.boolvar(shape=(n,), name="b")`; `shape=(n, m)` gives a numpy-style array: `x[i, j]`, `x[:, j]`; no `shape`, or `shape=1`, gives one variable that cannot be indexed, so write `shape=(n,)` when n may be 1; give every variable a distinct `name` (two variables both named `"v"` made a satisfiable model come back UNSAT)
- **Logic constraints:** `&`, `|`, `~` (not Python `and`/`or`/`not`; parenthesise comparisons: `(x > 2) & (y < 8)`); `a.implies(b)`; `b == (x > 3)` (reification); `cp.any(bs)`; `cp.all(bs)`
- **Arithmetic constraints:** `==`, `!=`, `<`, `<=`, `>`, `>=`; `cp.sum(xs)`; `cp.sum(w * x)` (w a numpy array); `x * y`; `x // k`; `x % k`; `cp.abs(e)`; `cp.max(xs)`; `cp.min(xs)`
- **Other constraints:**
  - counting: `cp.AllDifferent(xs)`; `cp.Count(xs, v)`; `cp.GlobalCardinalityCount(xs, vals, cnts)`; `cp.NValue(xs)`
  - indexing/extensional: `cp.cpm_array(arr)[idx]` (element, 0-based); `cp.Table(xs, rows)`; `cp.Regular(xs, [(q, v, q2), ...], start, accepting)`
  - ordering: `cp.Increasing(xs)`; `cp.LexLessEq(xs, ys)`
  - graph: `cp.Circuit(succ)` (0-based, one cycle through every node, so no self-loops); there is no `cp.SubCircuit` in 1.1.1 (partial tours need a dummy depot or an explicit model)
  - scheduling: `cp.Cumulative(start, duration, end, demand=d, capacity=c)`; `cp.NoOverlap(start, duration, end)` (`end` is optional since CPMpy 1.1; zero-duration tasks never overlap and use no resource); optional tasks: `cp.NoOverlapOptional(..., is_present=...)`, `cp.CumulativeOptional`
- **Objectives and solving:** `model.minimize(e)` / `model.maximize(e)`; `model.solve()` (True if a solution); `x.value()`; `model.objective_value()`

## Efficient modelling
Once the model is correct, these often help OR-Tools CP-SAT:
- **Native globals:** `cp.AllDifferent`, `cp.Circuit(succ)`, `cp.NoOverlap(start, dur, end)`, `cp.Cumulative(start, dur, end, demand=d, capacity=c)`, `cp.Inverse`, `cp.Table`, `cp.Regular` each post one native CP-SAT call, usually stronger than pairwise reified `|` or `->`.
- **Linear 0/1:** an assignment as a boolean matrix with `cp.sum(row) == 1` and costs as `cp.sum(w * x)` are linear, used by CP-SAT's LP relaxation; `x * y`, `//`, `%`, `abs` of variables become separate constraints on auxiliary variables.
- **Tight domains:** valid bounds from the data in `cp.intvar(lb, ub)`, also for start, end and objective; `cp.InDomain(succ[i], nbrs)`.
- **Optional and alternative tasks:** one option is a presence `cp.boolvar` per task: `cp.NoOverlapOptional(st, dur, en, pres)` for a no-overlap resource, `cp.Cumulative(st, dur, en, demand=[d * p for d, p in zip(demands, pres)], capacity=c)` for a cumulative one (demand 0 when absent). A task that runs on one of K machines can be one Boolean `on[i, k]` per machine with `cp.sum(on[i, :]) == 1` and one `NoOverlapOptional(st, dur, en, on[:, k])` per machine.
- **Symmetry:** for items identical in data and role: `cp.Increasing(xs)`, `cp.LexLessEq(row_a, row_b)`.
- **Implied constraints:** redundant totals: `cp.sum(bs) == k` over a partition, Σ capacity ≥ Σ demand.

Docs: https://cpmpy.readthedocs.io/
