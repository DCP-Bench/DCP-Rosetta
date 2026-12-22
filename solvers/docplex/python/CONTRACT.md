# docplex_cplex: how this integration realises the submission contract

Read [the submission contract](../../CONTRACT.md) first; this file only says how DOcplex
(Python, CPLEX) expresses it. Runner: [run.py](run.py), which takes only `emit` and
`finish` from [runner/runtime.py](../../../runner/runtime.py) and does its own solving.

## Submission file

One Python file, `model.py`. It may import `docplex` and the standard library; nothing
else is installed (no NumPy), and no other file of yours is staged.

## Entrypoint

```python
def create_model(instance) -> tuple[docplex.mp.model.Model, dict]:
```

The runner imports the file as module `candidate` and calls `create_model(instance)` once.
Models retained before 2026-11-11 name it `build(instance)`, which the runner still
accepts; write `create_model`. It must return a 2-tuple
(not a list) `(model, outputs)` with `model` a `docplex.mp.model.Model`. Anything the
module prints goes to stderr.

## Instance

`instance` is the JSON object as a plain Python `dict`: integers, Booleans, strings, and
nested `list`s, 0-based.

## Outputs

`outputs` is a non-empty `dict` mapping each declared output name to a docplex variable,
a linear expression, a Python integer or Boolean, or a nested `list`/`tuple` of these.
Integer and binary variables are rounded to the nearest integer and linear expressions
are evaluated over the rounded values. A `binary_var` is reported as `0`/`1`, not as a
Boolean. A value that is not within 1e-6 of an integer is rejected (`execution_error`).

## Objective

`model.minimize(expr)` or `model.maximize(expr)`; the runner reads
`model.has_objective()`. No call (or `minimize(0)`) is a satisfaction problem. Any other
constant (`minimize(3)`) makes `has_objective()` true, so the runner treats the model as
an optimisation with that constant as the proven optimum.

The objective reported with each solution is the objective expression evaluated on that
solution (its constant included, integer variables rounded), in the model's own direction.
The incumbents are CPLEX's incumbent objective, which already has the model's constant and
direction (CPLEX maximises natively and keeps the constant as the objective offset).

## Solving

- Forced over the submission's own parameters: `threads = 1`,
  `mip.tolerances.mipgap = 0` (CPLEX's default 1e-4 relative gap ends the search with
  status 102, "integer optimal, tolerance", short of the optimum), `timelimit` = the
  budget left, and `log_output=False`. Other parameters you set are kept.
- Status codes: 1, 101, 102 with a solution are proven (`solved`); 3, 103 `unsat`;
  2, 118 `error` (objective unbounded); 11, 107, 108 `timeout`; any other code `error`.
  On 4 or 119 (infeasible or unbounded) the runner re-solves once with
  `preprocessing.reduce = 1` (primal reductions only) and maps the new code.
  `DOcplexLimitsExceeded` is `unsupported`.
- Incumbents: during the first solve of an optimisation only, a CPLEX generic callback in
  the global-progress context (informational: same nodes and iterations as without it)
  reports each improving integer incumbent objective as an `incumbent`, with the seconds
  since `solve()` was called. A model presolve solves outright gets no call, so the proven
  optimum is reported when the solve returns if it was not the last one reported.
- Enumeration: after the first proven solve the objective is pinned by a range
  (±0.5 around the optimum for an integral objective) and removed; each next solve adds
  a no-good over the integer variables under the declared outputs (a linear term per
  binary, two indicator constraints per general integer; fixed variables skipped).
  A repeated output value is re-solved, not emitted. Infeasible after a no-good, or no
  unfixed variable left to move, is `complete`.
- Time: the deadline is set before `create_model` runs, so building spends the budget. Each solve
  gets the time left; a SIGALRM at budget + 5 s, armed over `create_model` and the whole loop,
  turns a hang in Python into `timeout`.

## Compilation

None.

## Environment

Image `dcp-eval/docplex_cplex:v1`: Python 3.12.11 (`/usr/local/bin/python`), docplex
2.32.264 on the cplex 22.2.0.1 wheel, whose `cplex.__version__` reports `22.2.0.0`.
Installed: `cplex`, `docplex`, `six` and the standard library (`json` included); no NumPy.
The wheel is the CPLEX Community Edition: no licence file, and it refuses a model above
1000 variables or 1000 constraints with `DOcplexLimitsExceeded: **** Promotional version.
Problem size limits (1000 vars, 1000 consts) exceeded, model has ... CPLEX code=1016`.
No environment variables of note; the container runs without network. For an ad hoc run,
`--entrypoint sh` bypasses `/opt/runner/run.py`.

## Traps

- The Community Edition limit (see Environment) counts indicator constraints. It is
  reported as `unsupported`, which the evaluator records as `unsupported_capability`.
  Enumeration adds rows of its own: one range
  pinning the objective, one no-good per extra solution, and per general-integer output
  variable up to two binaries and two indicators.
- With `solution_limit > 1`, any continuous variable under an output is `unsupported`.
  That includes the hidden continuous variable of `model.abs`, `model.max` and
  `model.min`: tie such a value to an `integer_var` and declare that instead.
- `*_var_matrix` and `*_var_dict` return dicts. Keyed by tuples they crash serialisation
  (`execution_error`); keyed by ints they become a JSON object (`invalid_output`).
  Return lists: `[[x[i, j] for j in cols] for i in rows]`.
- The no-good is over the variables an output is built from, not its value: an output
  expression over many variables makes the runner re-solve through every assignment
  with the same value. Declare such an output as its own integer variable.

## Skeleton

The frame of an optimisation submission; the model goes where the comment says. A complete submission is the pilot fixture
[tests/fixtures/model_docplex.py](../../../tests/fixtures/model_docplex.py).

```python
from docplex.mp.model import Model


def create_model(instance):
    """<What the problem is.>"""
    n = instance["n"]  # <what the field holds>
    model = Model("<problem>")
    x = model.integer_var_list(n, 0, n - 1, name="x")  # <the declared output>
    # ... the model: constraints with `model.add_constraint(...)`, and for an optimisation
    # `model.minimize(...)` or `model.maximize(...)`
    return model, {"x": x}
```

## Standalone run

The header (the first lines of the file) and the run block (the last):

```python
# <problem>: a CPLEX (Python) model from DCP Rosetta.
# Download the `<problem>.json` instances from the model's page:
#   https://dcp-bench.github.io/DCP-Rosetta/problems/<problem>.html
# Then run it on the first instance (after `pip install docplex cplex`; the CPLEX that comes
# with pip allows models up to 1000 variables and 1000 constraints):
#   python <problem>.py <problem>.json
```

```python
if __name__ == "__main__":
    import json
    import sys

    instances = json.load(open(sys.argv[1]))
    index = 0 if len(sys.argv) <= 2 else int(sys.argv[2])

    model, outputs = create_model(instances[index])
    model.parameters.mip.tolerances.mipgap = 0  # prove the optimum; the default stops within 0.01% of it
    solution = model.solve()

    if solution:  # a proven optimum
        print("Objective value:", round(solution.objective_value))

        def value(out):  # a variable, a linear expression or a number, or lists of them
            if isinstance(out, (list, tuple)):
                return [value(item) for item in out]
            return out if isinstance(out, int) else round(out.solution_value)

        for name, output in outputs.items():
            print(name, "=", value(output))
    else:
        print("No solution:", model.solve_details.status)
```

Every model carries this header and run block, with `<problem>` replaced by the
problem id, so a reader can run it with `docplex` and `cplex`: the header as the first
lines, the run block as the last, the model between them. The runner loads the file as
module `candidate`, so the block never runs during evaluation.

The block sets the relative gap to 0 as the runner does. A model with no objective leaves
out the `mipgap` line and the objective line, and its comment reads `# a solution`.

A model without instance data calls `create_model({})`, takes no instances file, and has no
`Download` line, no `json` and `sys` imports and no `instances` lines. Its header is:

```python
# <problem>: a CPLEX (Python) model from DCP Rosetta.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/<problem>.html
# Run it (after `pip install docplex cplex`; the CPLEX that comes with pip allows models
# up to 1000 variables and 1000 constraints) with:
#   python <problem>.py
```

The CPLEX that comes with `pip install cplex` is the Community Edition, and refuses a model
above 1000 variables or 1000 constraints; the header says so.
