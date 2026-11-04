# OptalCP from Python

The `optalcp` package is the API; the solver is a separate binary that an edition package
provides. Read [SKILL.md](../SKILL.md) for the concepts, editions and statuses first.

## Install

```sh
pip install git+https://github.com/ScheduleOpt/optalcp-py@v2026.4.0      # the API (Python 3.11+)
pip install git+https://github.com/ScheduleOpt/optalcp-py-bin-academic@<tag>   # academic edition
```

The academic edition's repository is private: its install needs a GitHub account the vendor
has granted (see the editions page). The free Preview edition is
`pip install git+https://github.com/ScheduleOpt/optalcp-py-bin-preview@<tag>`; it cannot read
variable values, so do not use it to check solutions. The full edition is
`optalcp-py-bin`, licensed by the vendor.

The API looks for an edition in this order: `OPTALCP_SOLVER` (a path to the binary),
`optalcp_bin`, `optalcp_bin_academic`, `optalcp_bin_preview`, then `optalcp` on `PATH`.
`optalcp.Solver.find_solver()` reports which one would run. No binary gives a
`FileNotFoundError`.

## Quick start

```python
import optalcp as cp

model = cp.Model()
x = model.int_var(0, 5, name="x")
y = model.int_var(0, 5, name="y")
model.enforce(x + y == 5)
model.minimize(x)

result = model.solve({"timeLimit": 10, "nbWorkers": 1})
if result.solution is not None:
    print(result.objective, result.solution.get_value(x), result.solution.get_value(y))
```

Expected: objective `0`, `x` 0 and `y` 5 with the academic or full edition. With Preview, the
objective is `0` and both values are `None` (checked with the Preview wheel 2026.4.0).

## Variables

| Call | Makes |
|---|---|
| `model.int_var(min, max, optional=False, name=None)` | integer variable |
| `model.bool_var(optional=False, name=None)` | Boolean variable |
| `model.interval_var(start=None, end=None, length=None, optional=False, name=None)` | interval (start, end, length); a range is a `(min, max)` tuple |

An optional variable may be absent from a solution: `solution.is_present(var)` says so, and
`get_value` returns `None`.

## Constraints and objective

- `model.enforce(expr)`: posts a Boolean expression (`x + y == n`, `x != v`, `a <= b`) or a
  list of them.
- `expr.or_(other)` and `~expr` combine Boolean expressions; `model.or_(a, b)` is the same.
- `model.end_before_start(a, b, delay=0)`, `model.no_overlap(intervals)`, `model.sum(terms)`:
  scheduling and arithmetic helpers; each returns a constraint or an expression.
- `model.minimize(expr)` / `model.maximize(expr)`: one objective, with an integer expression.

## Solving

`model.solve(parameters=None, warm_start=None)` returns a `SolveResult`.

| Attribute | Meaning |
|---|---|
| `solution` | a `Solution`, or `None` when no solution was found |
| `proof` | optimality (with an objective) or infeasibility was proven |
| `objective`, `objective_bound` | the best objective and the bound |
| `nb_solutions` | solutions found during the search |
| `solution_valid` | whether the solution was verified (`None` when not checked) |

`Solution` methods: `get_value(var)` (an int, a Boolean, or a `(start, end)` tuple for an
interval), `get_start`, `get_end`, `get_length`, `is_present`, `is_absent`, `get_objective`.

Parameters are a dict (or a `Parameters` object): `timeLimit` (seconds), `nbWorkers`,
`solutionLimit`, `randomSeed`, `verifySolutions`.

## All solutions

No solution pool is kept. Enumerate by no-goods, as SKILL.md describes:

```python
import functools

def next_solution(model, variables, result, limit=1):
    """Rule out the current assignment of `variables` and solve again."""
    differs = [v != result.solution.get_value(v) for v in variables]
    model.enforce(functools.reduce(lambda a, b: a.or_(b), differs))
    return model.solve({"timeLimit": 60, "nbWorkers": 1, "solutionLimit": limit})
```

For an optimisation, pin the objective first (`model.enforce(obj == result.objective)`) after the
proof, so that every later solution is optimal. A search that returns no solution with
`proof` true has no solution left.

## Common issues

| Symptom | Fix |
|---|---|
| `None` for every value | Preview edition: install the academic or full edition. |
| `FileNotFoundError: OptalCP solver not found` | Install an edition package, or set `OPTALCP_SOLVER`. |
| Log text on stdout | The solver writes its log to standard output. Redirect it when stdout carries data. |
| Results change between runs | Use `nbWorkers: 1` with a fixed `randomSeed`. |
