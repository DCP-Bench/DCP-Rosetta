# cpoptimizer_python: how this integration realises the submission contract

Read [the submission contract](../../CONTRACT.md) first; this file only says how docplex.cp
(Python, CP Optimizer) expresses it. Runner: [run.py](run.py), which takes only `emit` and
`finish` from [runner/runtime.py](../../../runner/runtime.py) and does its own solving.

## Submission file

One Python file, `model.py`. It may import `docplex.cp` and the standard library; nothing
else is installed (no NumPy), and no other file of yours is staged.

## Entrypoint

```python
def build(instance) -> tuple[docplex.cp.model.CpoModel, dict]:
```

The runner imports the file and calls `build(instance)` once. It must return a 2-tuple
(not a list) `(model, outputs)` with `model` a `docplex.cp.model.CpoModel`. Anything the
module prints goes to stderr.

## Instance

`instance` is the JSON object as a plain Python `dict`: integers, Booleans, strings, and
nested `list`s, 0-based.

## Outputs

`outputs` is a non-empty `dict` mapping each declared output name to a CP Optimizer integer
variable (`integer_var`, `binary_var`, or a list of them), a Python `int` or `bool`, or a
nested `list`/`tuple` of these. A variable is reported by its solution value; a Boolean
variable (`binary_var`) is reported as `0`/`1`.
A declared output variable that no constraint mentions is still reported: the runner posts
`x >= min(domain)` for each one, so it keeps its domain (and enumerates over it).

An expression such as `n - x` is not an output: it is refused (`execution_error`). Give it
its own variable, `y = integer_var(...)` with `model.add(y == n - x)`, and declare `y`.

## Objective

`model.add(minimize(expr))` or `model.add(maximize(expr))` with a numeric expression; no call
is a satisfaction problem. The runner reads the objective from the model and treats the
proven optimum (CP Optimizer's objective value at status `Optimal`) as the optimum. An
objective that is not integral is `unsupported`.

The objective reported with each solution is CP Optimizer's objective value of that solution,
which is the model's own expression (its constant included) in the model's own direction.

## Solving

- Forced over the submission's own parameters: `Workers = 1`, `TimeLimit` = the budget left,
  and the executable (see Environment). Other parameters you set are kept.
- Statuses: `Optimal` with a solution is proven; `Infeasible` is `unsat`; `Feasible` with an
  objective (an incumbent that was not proven) and `Unknown` are `timeout`, with no solution
  emitted for an unproven optimum.
- Enumeration: after the proven optimum, each further solution comes from a fresh build of the
  model with the objective pinned to the optimum (`objective == optimum`) and a no-good over
  the declared integer variables of every assignment emitted so far. A repeated output value is
  never emitted twice. Infeasible after a no-good is `complete`.
- Incumbents: during the first solve of an optimisation only, a CP Optimizer callback
  (`CpoCallback`, event `Solution`) reports each improving integral objective as an
  `incumbent`, with the seconds since the solve started. Once the optimum is proven it is
  reported as the last incumbent if it was not already.
- Time: the deadline is set before `build` runs, so building spends the budget. A SIGALRM at
  budget + 5 s, armed over `build` and the whole loop, turns a hang in Python into `timeout`.

## Compilation

None.

## Environment

Image `dcp-eval/cpoptimizer_python:v1`: Python 3.12.11 (`/usr/local/bin/python`), docplex
2.32.264 and the cplex 22.2.0.1 wheel. The wheel's `cpoptimizer` executable is the CP
Optimizer Community Edition and sits on PATH in `/usr/local/bin`; `run.py` uses it unless
`DCP_CPOPTIMIZER_EXEC` is set. Installed: `cplex`, `docplex`, `six` and the standard library
(`json` included); no NumPy. No licence file and no network are needed in the container.

With a CPLEX Optimization Studio install bound (`licence` in `metadata.json`, mounted at
`/run/licence/cplex_studio`), the evaluator sets `DCP_CPOPTIMIZER_EXEC` to its
`cpoptimizer/bin/x86-64_linux/cpoptimizer`, and the run uses that edition. A run without the
licence (`DCP_LICENCE_CPOPTIMIZER=none`) uses the Community Edition, which is `size-limited`.
The licence is never built into the image.

## Traps

- The Community Edition refuses a model whose search space exceeds 2^1000 (it names that
  limit in its message): 3000 free Booleans is refused, while a sum of 3000 fixed-domain
  variables is accepted. A refusal is reported as `unsupported`, not as an error in the model.
  With a CPLEX Optimization Studio install bound, the size limit is gone: the same model
  runs.
- Outputs are read after the solve, so an output variable that the model leaves unconstrained
  takes a value the solver chose, not a value you meant. Constrain what is declared.
- Enumeration rebuilds the model every round: `build` must be deterministic (no randomness
  without a fixed seed, no dependence on time), or the no-goods refer to other variables.

## Skeleton

The frame of a submission; the model goes where the comment says. A complete submission is
the pilot fixture [tests/fixtures/model_cpoptimizer.py](../../../tests/fixtures/model_cpoptimizer.py).

```python
"""<problem>: <what the problem is>."""
from docplex.cp.model import CpoModel
from docplex.cp.expression import integer_var


def build(instance):
    n = instance["n"]  # <what the field holds>
    model = CpoModel()
    x = [integer_var(0, n - 1, name=f"x_{i}") for i in range(n)]  # <the declared output>
    # ... the model: constraints with `model.add(...)`, and for an optimisation
    # `model.add(minimize(expr))` or `model.add(maximize(expr))`; no `model.solve()`
    return model, {"x": x}
```
