---
name: dcp-optalcp
description: OptalCP, a constraint programming solver for scheduling (interval variables, no-overlap, cumulative resources, precedences), used from Python through its optalcp package. Use when writing, debugging or explaining OptalCP models, installing the OptalCP solver binary, reading solutions, or enumerating all or all optimal solutions.
license: Proprietary (edition-dependent)
compatibility: "Python 3.11+ with the optalcp API (2026.11.0) and a licensed OptalCP edition: the academic edition (free for research and teaching) or the full edition (commercial). The free Preview edition reports objective values only, not variable values, so it cannot read solutions. Tested with the academic edition 2026.11.0."
metadata:
  domain: constraint-programming
  solver: optalcp
  paradigm: cp
  interfaces: "python"
---

# OptalCP

OptalCP is a constraint programming solver aimed at scheduling. You declare **integer, Boolean and interval variables**, add constraints (linear, global and scheduling ones), optionally set one objective, then solve. Interval variables have a start, an end and a length; they may be optional (absent from a solution). The solver is a native library behind a small Python API: the Python process starts the solver binary and exchanges the model with it.

Official docs: [OptalCP documentation](https://optalcp.com/docs/Quick%20Start/python) and [Python API reference](https://optalcp.com/python-api/api.html).

## Pick an interface

Read this file, then the one interface file for your language.

| Language | Read | Package |
|---|---|---|
| Python | [interfaces/python.md](interfaces/python.md) | `optalcp` (the API) plus an edition's binary package |

Only the Python binding is described here.

## Editions and what they report

| Edition | Solution values | Notes |
|---|---|---|
| Preview | masked: every variable is absent (`get_value` gives `None`) | Free, public. Objective values are correct. |
| Academic | full | Free for academic research and teaching; requested from the vendor, installed from a private repository. |
| Full | full | Commercial licence. |

A model that is checked on its variable values needs the academic or the full edition. The
edition is picked from what is installed: `optalcp_bin` (full) before `optalcp_bin_academic`
before `optalcp_bin_preview`, unless the environment variable `OPTALCP_SOLVER` names a binary.
Install the API with `pip install git+https://github.com/ScheduleOpt/optalcp-py@v2026.11.0` and
an edition's package in the same way (its own `pip install git+...` line, from the edition page).

## Modelling

- Variables: `model.int_var(lb, ub, name=...)`, `model.bool_var(name=...)`,
  `model.interval_var(length=..., name=...)`. Every integer variable has finite bounds.
- Constraints: `model.enforce(expr)` posts a Boolean expression such as `x + y == n`, `x < y`
  or `x != v`. Expressions are built with Python operators (`+`, `-`, `*` with an integer on
  either side, comparisons) and combine with `.or_()`, `.and_()` and `~`; never with Python's
  `and`/`or`, which do not build expressions. A Boolean variable counts as 0/1 in arithmetic
  (`3 * b`).
- No all-different constraint exists: post `x != y` for each pair.
- Arithmetic helpers: `model.sum(iterable)`, `model.max(list)`, `model.min(list)`,
  `expr.abs()`, `model.element(array, index)`.
- Objective: `model.minimize(expr)` or `model.maximize(expr)`, at most one; with none the
  problem is satisfaction.
- Scheduling: `model.end_before_start(a, b)`, `model.no_overlap(...)`; an interval's
  `iv.start()`, `iv.end()` and `iv.length()` are integer expressions, so a makespan is
  `model.max([iv.end() for iv in tasks])`. See the interface file for the catalogue.

## Solving

- `result = model.solve(parameters)` returns a `SolveResult`. Parameters are a dict, for
  example `{"timeLimit": 60, "nbWorkers": 1, "searchType": "FDS"}`.
- **One worker needs `searchType`.** By default the workers form a portfolio: half run large
  neighbourhood search (LNS), the rest failure-directed search (FDS, FDSDual). A single worker
  gets LNS, which finds good solutions but never proves optimality, so an optimisation with
  `nbWorkers: 1` alone ends at its time limit unproven. With one worker set
  `"searchType": "FDS"`: it still finds solutions, and proves. With several workers the
  default portfolio proves too.
- `result.solution` is the best solution found, or `None`. `result.proof` is true when the
  solver proved optimality (with an objective) or infeasibility (without a solution).
- `result.objective` and `result.objective_bound` give the values, as floats even for an
  integer objective: use `int(result.objective)` before putting it in a constraint.
  `result.nb_solutions` counts the solutions found.
- Values: `result.solution.get_value(var)` for an int or Boolean variable; `get_start`,
  `get_end`, `get_length` for an interval variable. An absent value is `None`.

| Parameter | Meaning |
|---|---|
| `timeLimit` | seconds |
| `nbWorkers` | parallel search workers (default: one per core); 1 is deterministic |
| `searchType` | `Auto` (default portfolio), `LNS`, `FDS`, `FDSDual`, `SetTimes`; set `FDS` with one worker |
| `solutionLimit` | stop after this many solutions |
| `randomSeed` | seed; deterministic with one worker |
| `printLog` | `False` keeps the solver's log off standard output |

## All solutions

The solver keeps only the best solution, with no pool. To enumerate:

1. For an optimisation, solve to proof, then pin the objective to its value
   (`model.enforce(objective == int(result.objective))`) so only optimal solutions remain.
2. Read the values of the variables that matter.
3. Rule that assignment out with a no-good over those variables:
   `(x1 != v1).or_(x2 != v2).or_(...)` posted with `model.enforce`, and solve again with
   `solutionLimit` 1.
4. Stop when the solver reports no solution with `proof` true: the search is exhausted.

Enumeration is exact only over the variables in the no-good. A variable outside it can take
many values for one assignment of the others.

## Common issues

| Symptom | Fix |
|---|---|
| `get_value` returns `None` for every variable | The Preview edition is installed. Install the academic or full edition; Preview reports objective values only. |
| `OptalCP solver not found` | No edition is installed or visible. Install an edition package, or set `OPTALCP_SOLVER` to a binary. |
| No solution and `proof` is false | The time limit ran out before a solution or a proof, so it is not infeasibility. Check `proof` before reporting "no solution". Give more time or simplify the model. |
| An optimisation never proves optimality, even a tiny one | `nbWorkers: 1` without `searchType`: the lone worker runs LNS only. Add `"searchType": "FDS"`. |
| `TypeError: Expected IntExpr, int, or bool. Got float` | `result.objective` is a float: write `int(result.objective)`. |
| Optimal value differs between runs | Several workers search differently. Set `nbWorkers` to 1 with `"searchType": "FDS"`, and a `randomSeed`. |
| An expression cannot be read as a value | Only variables and constants have values; put the expression in a variable with a constraint that equals it. |

## Further reading

- [OptalCP documentation](https://optalcp.com/docs/Quick%20Start/python)
- [Python API reference](https://optalcp.com/python-api/api.html)
- Sources and what each claim rests on: [sources.md](sources.md)
