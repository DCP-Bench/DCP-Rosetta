# OptalCP (Python) — Python, constraint programming solver for scheduling with interval variables

## Minimal working example (knapsack)
```python
import optalcp as cp
values, weights, capacity = [6, 10, 12], [1, 2, 3], 5
model = cp.Model()
x = [model.bool_var(name=f"x{i}") for i in range(3)]
model.enforce(model.sum(w * xi for w, xi in zip(weights, x)) <= capacity)
model.maximize(model.sum(v * xi for v, xi in zip(values, x)))
result = model.solve({"printLog": False})
print(int(result.objective), [result.solution.get_value(v) for v in x])
```

## API
- **Decision variables:** `model.int_var(0, 9, name="x")` (`min=`, `max=`; default range 0..`cp.IntVarMax`); `model.bool_var(name="b")`; `model.interval_var(start=, end=, length=, optional=False, name=)` (each an int or a `(min, max)` tuple, `None` keeps a default bound; never an expression, use `iv.length() == e`; `optional=True` may be absent); `iv.start()`, `iv.end()`, `iv.length()` (integer expressions); `iv.presence()` (Boolean expression)
- **Logic constraints:** `model.enforce(expr)` posts a Boolean expression or a list of them (a bare comparison is not posted); `&`, `|`, `~` (or `a.and_(b)`, `a.or_(b)`, `a.not_()`); Python `and`/`or` silently keep one operand and `not` gives a plain bool; parenthesise comparisons: `(x > 2) & (y < 8)`; `a.implies(b)`; `b == (x > 3)` (reification); a Boolean counts as 0/1: `3 * b`; an expression with an absent operand is absent, and `enforce` only rejects `False`
- **Arithmetic constraints:** `==`, `!=`, `<`, `<=`, `>`, `>=` inside `model.enforce(...)`; `model.sum(xs)` (list or generator); `k * x`; `x * y`; `x // k` (truncates toward zero); `e.abs()`; `model.max(xs)`; `model.min(xs)`; `model.max2(a, b)`; `e.in_range(lo, hi)`; no `%`; no all-different (post `x != y` per pair)
- **Other constraints:**
  - indexing/extensional: `model.element(array, idx)` (0-based, `array` of ints)
  - ordering: `model.lex_le(xs, ys)` (also `lex_lt`, `lex_ge`, `lex_gt`)
  - scheduling: `a.end_before_start(b, delay=0)` (also `start_before_start`, `end_before_end`, `start_before_end`, `end_at_start`; satisfied when either is absent); `model.no_overlap(intervals, transitions=None)` (absent ones ignored; `transitions[i][j]` minimum gap from the i-th to the j-th interval, over all pairs); `model.pulse(iv, height)` and `model.enforce(model.sum(pulses) <= capacity)` (cumulative, `height >= 0`); `model.alternative(main, options)` (one present option equals `main`); `model.span(main, covered)` (`main` spans its present intervals)
- **Objectives and solving:** `model.minimize(e)` / `model.maximize(e)` (one objective); `result = model.solve({"timeLimit": 60, "nbWorkers": 4, "searchType": "FDS", "printLog": False})` (the log goes to stdout unless `printLog` is False; with `"nbWorkers": 1` set `"searchType": "FDS"`, else optimality is never proven); `result.solution` (`None` if none found); `result.proof` (optimal or infeasible; False for a solved satisfaction problem); `result.objective` (float); `result.solution.get_value(v)` (an interval gives `(start, end)`; `None` if absent); `get_start(iv)`, `get_end(iv)`, `is_present(iv)`

## Efficient modelling
Once the model is correct, these often help OptalCP (CP):
- **Scheduling globals:** `model.no_overlap(tasks)` and `model.enforce(model.sum(model.pulse(t, h) for t, h in zip(tasks, hs)) <= cap)` are one constraint each, usually stronger than a disjunction per task pair.
- **Optional intervals:** `model.alternative(main, options)` plus `model.no_overlap(options_on_machine)`; absent options are ignored.
- **Tight bounds:** `interval_var(start=(0, H), end=(None, H), length=p)`; defaults reach `cp.IntervalMax`.
- **Lookups:** `model.element(row, idx)` with `idx = model.int_var(0, len(row) - 1)`.
- **Objective:** `model.minimize(model.max([t.end() for t in tasks]))`; profit of optional tasks `t.presence() * p`.
- **Symmetry, implied:** for identical tasks `a.start_before_start(b)`; a valid lower bound `model.enforce(makespan >= lb)`.
- **Search:** `searchType` `"FDS"` proves optimality, `"LNS"` finds solutions; default `Auto` mixes both.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://optalcp.com/python-api/api.html
