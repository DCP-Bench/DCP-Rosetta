# Hexaly (Python, hexaly.optimizer) — Python, hybrid local-search and bounds optimizer over nonlinear, list, set and interval models

## Minimal working example (knapsack)
```python
import hexaly.optimizer as hx
values, weights, capacity = [6, 10, 12], [1, 2, 3], 5
with hx.HexalyOptimizer() as optimizer:
    optimizer.param.verbosity = 0
    model = optimizer.model
    x = [model.bool() for i in range(3)]
    model.constraint(model.sum(weights[i] * x[i] for i in range(3)) <= capacity)
    total = model.sum(values[i] * x[i] for i in range(3))
    model.maximize(total)
    model.close()
    optimizer.solve()
    print(total.value, [v.value for v in x])
```

## API
- **Decision variables:** `model.bool()`; `model.int(lo, hi)` (inclusive); `model.float(lo, hi)`; `model.list(n)` (ordered distinct subset of `0..n-1`; `model.count(l) == n` makes it a permutation); `model.set(n)` (unordered subset of `0..n-1`); `model.interval(lo, hi)`; `model.optional_interval(lo, hi)`
- **Logic constraints:** `model.constraint(e)` posts any Boolean expression; `model.and_(a, b)`, `model.or_(a, b)`, `model.xor(a, b)`, `model.not_(a)` (also `&`, `|`, `~`; a list or generator works too); `model.iif(c, a, b)` (c ? a : b); (c ⇒ d) is `~c | d`
- **Arithmetic constraints:** `+ - *`; `/` is real (-7 / 2 = -3.5), `//` floors (-4), `%` keeps the dividend's sign (-1), `**` returns a float; `== != < <= > >=` give 0/1 expressions you can sum or multiply (`3 * (x == 2)`); `model.sum(xs)` (list, generator or arguments; empty is 0); `model.prod(a, b)`; `model.min(a, b)`; `model.max(xs)`; `model.abs(e)`; Python `if`, `and`, `min`, `max` and chained `0 <= x < 3` on expressions raise `TypeError`
- **Other constraints:**
  - counting: `model.count(l)` (size of a list, set or array); `model.distinct(arr)` (array of the distinct values; no all-different constraint: pairwise `!=` or `model.count(model.distinct(arr)) == n`)
  - indexing/extensional: `arr = model.array([4, 5, 6])` (nested lists give 2-D; items may be expressions); `arr[i]` or `model.at(arr, i)`; `model.at(grid, i, j)` (0-based; an out-of-range index makes the solution infeasible, not an error; a plain Python list cannot be indexed by a decision); `model.index(l, v)` (position of v in a list, -1 if absent); `model.contains(s, v)`; `model.sort(arr)`; `model.and_(model.range(0, n), model.lambda_function(lambda k: e(k)))` and `model.sum(model.range(0, n), model.lambda_function(lambda k: e(k)))` (`model.range(0, n)` is `0..n-1`)
  - sets: `model.partition(a, b, c)`; `model.disjoint(a, b)`; `model.cover(a, b, c)`
  - scheduling: `model.start(t)`, `model.end(t)`, `model.length(t)`; `a < b` between intervals means `end(a) <= start(b)`; `model.presence(t)` (optional interval)
- **Objectives and solving:** `model.minimize(e)` / `model.maximize(e)` (at least one required, `model.minimize(0)` for satisfaction; several are lexicographic); `model.close()` before `optimizer.solve()`; `optimizer.solution.status` against `hx.HxSolutionStatus.OPTIMAL`, `FEASIBLE` (not proven), `INFEASIBLE` (nothing found, no proof) and `INCONSISTENT` (proven none); `e.value` (int, float, `list(l.value)`, `t.value.start()` / `.end()`: read inside the `with`; after `INFEASIBLE` the values break constraints); `optimizer.solution.get_objective_bound(0)`; `optimizer.param.set_gap_limit(0)` (default 1e-4 relative: `OPTIMAL` can be slightly short of the optimum); `optimizer.param.time_limit = 10` (whole seconds; default none, an unproven model never stops); `optimizer.param.nb_threads = 4` (fewer can leave the bound unproven); `optimizer.param.verbosity = 0` (the log goes to stdout)

## Efficient modelling
Once the model is correct, these often help Hexaly (local search with bounds):
- **Linear Booleans:** `model.bool()` with `model.sum(y[i]) == 1` and linear sums often reach `OPTIMAL`; `model.count(model.distinct(arr)) == n` or a `model.list(n)` stayed `FEASIBLE` in tests, pairwise `x[i] != x[j]` proved.
- **Tight domains:** `model.int(lo, hi)` with the real range.
- **Lookups:** `model.at(model.array(table), idx)` with `idx = model.int(0, len(table) - 1)`.
- **Direct expressions:** `model.minimize(model.max(loads))`, `model.iif(c, a, b)`, `model.sum(l > 0 for l in loads)` need no linearisation.
- **Sequences and groups:** `model.list(n)` for orders, `model.set(n)` with `model.partition(a, b)` for groups, intervals with `a < b` for scheduling; their optimum often stays `FEASIBLE`.
- **Symmetry and implied:** for interchangeable bins `loads[b] >= loads[b + 1]`; redundant `model.sum(loads) == total`.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://www.hexaly.com/docs/last/pythonapi/index.html
