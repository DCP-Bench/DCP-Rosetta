# CP Optimizer, Python (`docplex.cp`)

## Install

```sh
pip install docplex==2.32.264 cplex==22.2.0.1
```

The `cplex` wheel carries the CP Optimizer Community Edition as an executable named
`cpoptimizer` (installed on PATH in the environment's bin directory). `docplex.cp` runs that
executable as a subprocess; the Python `cplex` module is not used by `docplex.cp`.

The full CP Optimizer comes with IBM ILOG CPLEX Optimization Studio. Point docplex at its
executable with the context attribute:

```python
from docplex.cp.config import context
context.solver.local.execfile = "/path/to/cpoptimizer/bin/x86-64_linux/cpoptimizer"
```

## Quick start

```python
from docplex.cp.model import CpoModel
from docplex.cp.expression import integer_var
from docplex.cp.modeler import minimize

model = CpoModel()
x = integer_var(0, 10, name="x")
y = integer_var(0, 10, name="y")
model.add(x + y >= 7)
model.add(minimize(2 * x + 3 * y))
solution = model.solve()
print(solution.get_solve_status())   # Optimal
print(solution[x], solution[y], solution.get_objective_value())
```

Runnable copy: [assets/python/minimise-two-integers](../assets/python/minimise-two-integers/README.md).

`model.solve()` returns a solution object. Read values with `solution[var]` or
`solution.get_value(var)`, and the objective with `get_objective_value()`.

## Variables

- `integer_var(min, max, name=...)`, `integer_var_list(n, min, max, name=...)`.
- `binary_var(name=...)`, `binary_var_list(n, name=...)`: integer 0/1.
- `interval_var(...)` and `sequence_var(...)` for scheduling (`docplex.cp.expression`).

## Constraints and objectives

Post with `model.add(...)`. Comparisons and arithmetic on variables build expressions:
`x + y == 3`, `x != y`, `(x > 2) | (y < 1)` for a disjunction of Boolean expressions.
Global constraints come from `docplex.cp.modeler`: `all_diff`, `element`, `count`,
`no_overlap`, `cumul`, and others. Check the name and argument form in the module first.

- `minimize(expr)` and `maximize(expr)` are objectives: `model.add(minimize(expr))`.
- No objective means a satisfaction problem.

## Solving and parameters

```python
from docplex.cp.config import context
context.params.TimeLimit = 10          # seconds
context.params.Workers = 1
solution = model.solve()
```

Parameters are set on `context.params`; the solver reads them at each solve.

Statuses (`docplex.cp.solution`): `SOLVE_STATUS_OPTIMAL`, `SOLVE_STATUS_FEASIBLE`,
`SOLVE_STATUS_INFEASIBLE`, `SOLVE_STATUS_UNKNOWN`. Check `solution.is_solution()` before
reading values.

## All solutions

CP Optimizer returns one solution per solve. To enumerate, build the model again, add a
no-good for each assignment already found, and solve again until the model is infeasible:

```python
from docplex.cp.modeler import logical_or

def forbid(model, pairs):
    """pairs: (variable, value) for the declared integer variables of one assignment."""
    differs = [v != val for v, val in pairs]
    expr = differs[0]
    for other in differs[1:]:
        expr = logical_or(expr, other)
    model.add(expr)
```

For all optimal solutions, first find the optimum and prove it, then pin the objective to it
(`model.add(obj_expr == best)`) on each rebuild before forbidding.

## Common issues

- A declared output that is an expression instead of a variable has no value of its own in
  the solution: tie it to a fresh variable (`y = integer_var(...)`, `model.add(y == expr)`).
- A model over the Community Edition limits fails to solve; the message names the limit. A
  smaller model or the full edition is the remedy.
- `solution[var]` on an unsolved model raises; check the status first.
- Non-integral objective values: the objective is a float expression; round only after
  checking that it is integral.
