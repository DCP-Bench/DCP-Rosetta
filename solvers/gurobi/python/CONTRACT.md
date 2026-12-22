# gurobipy_python: how this integration realises the submission contract

Read [the submission contract](../../CONTRACT.md) first; this file only says how gurobipy
(Python, Gurobi) expresses it. Runner: [run.py](run.py), which takes only `emit` and
`finish` from [runner/runtime.py](../../../runner/runtime.py) and does its own solving.

## Submission file

One Python file, `model.py`. It may import `gurobipy`, `numpy`, `scipy` and the standard
library; nothing else is installed, and no other file of yours is staged.

## Entrypoint

```python
def create_model(instance) -> tuple[gurobipy.Model, dict]:
```

The runner imports the file as module `candidate` and calls `create_model(instance)` once.
Models retained before 2026-11-03 name it `build(instance)`, which the runner still
accepts; write `create_model`. It must return a 2-tuple
(not a list) `(model, outputs)` with `model` a `gurobipy.Model`. Anything the module
prints goes to stderr.

## Instance

`instance` is the JSON object as a plain Python `dict`: integers, Booleans, strings, and
nested `list`s, 0-based.

## Outputs

`outputs` is a non-empty `dict` mapping each declared output name to a `gp.Var`,
`LinExpr` or `QuadExpr`, a Python/NumPy integer or Boolean, or a nested `list`/`tuple`
of these. Anything with `.tolist()` (an `MVar`, a NumPy array) is expanded element by
element. Integer and binary variables are rounded to the nearest integer and expressions
are evaluated over the rounded values. A `GRB.BINARY` variable is reported as `0`/`1`.
A value that is not within 1e-6 of an integer is rejected (`execution_error`).

## Objective

`model.setObjective(expr, GRB.MINIMIZE)` or `GRB.MAXIMIZE`. An objective with no
variable terms (never set, or a constant) is a satisfaction problem; more than one
objective (`NumObj > 1`) is `unsupported`.

The objective reported with each solution is the objective expression evaluated on that
solution (its constant included, integer variables rounded), in the model's own direction.
The incumbents are Gurobi's `MIPSOL_OBJ`, which already has the model's constant
(`ObjCon`) and direction (Gurobi maximises natively).

## Solving

- Forced over the submission's own parameters: `OutputFlag = 0` (no solver log),
  `Threads = 1`, `MIPGap = 0` (Gurobi's default 1e-4 relative gap reports `OPTIMAL` short
  of the optimum) and `TimeLimit` = the budget left. Other parameters you set are kept.
- Status: `OPTIMAL` with a solution is proven; `INFEASIBLE` is `unsat`; `UNBOUNDED` is
  `error` (objective unbounded); `TIME_LIMIT` is `timeout`; any other status is `error`.
  On `INF_OR_UNBD` the runner re-solves once with `DualReductions = 0` and maps the new
  status. `SIZE_LIMIT_EXCEEDED` is `unsupported`, any other `GurobiError` `error`.
- Incumbents: the first solve of an optimisation passes a `MIPSOL` callback (it only reads)
  that reports each improving integer `MIPSOL_OBJ` as an `incumbent`, with the seconds
  since `optimize()` was called. Later solves pass none.
- Enumeration is not pool-based: after the first proven solve the objective is pinned by
  two constraints (±0.5 around the optimum for an integral objective) and replaced by 0;
  each next solve adds a no-good over the integer variables under the declared outputs
  (a linear term per binary, two indicator constraints per general integer; fixed
  variables skipped). A repeated output value is re-solved, not emitted. Infeasible after
  a no-good, or no unfixed variable left to move, is `complete`.
- Time: the deadline is set before `create_model` runs, so building spends the budget. Each solve
  gets the time left; a SIGALRM at budget + 5 s, armed over `create_model` and the whole loop,
  turns a hang in Python into `timeout`.

## Compilation

None.

## Environment

Image `dcp-eval/gurobipy_python:v1`: Python 3.12.11 (`/usr/local/bin/python`), gurobipy
13.0.3 (Gurobi Optimizer 13.0.3), NumPy 2.4.6, SciPy 1.18.1; the standard library (`json`
included) and nothing else. The wheel's bundled licence needs no licence file and no
network (the container has none) and expires 2027-11-29. It refuses a model above 2000
variables or 2000 linear constraints with `GurobiError` 10010 (`SIZE_LIMIT_EXCEEDED`):
`Model too large for size-limited license; visit https://gurobi.com/unrestricted for more
information`. Its banner (`Restricted license - for non-production use only - expires
2027-11-29`) is printed from C to file descriptor 1; the runner keeps the protocol on its
own copy of that descriptor and sends fd 1, and everything the submission prints, to
stderr. For an ad hoc run, `--entrypoint sh` bypasses `/opt/runner/run.py`.

On a machine configured with a Gurobi token server (`python -m evaluation.licences set
gurobi FILE`), the evaluator binds a client licence at `/run/licence/gurobi.lic`
(`GRB_LICENSE_FILE`) and relays the server through a socket. The container still has no
network, and the size limit is lifted. A model must work either way: everything
above holds without the server, and the result's `licence` says which edition ran
(`licensed` or `size-limited`). If the server refuses or cannot be reached, the result is
`licence_unavailable`, which says nothing about the model.

## Traps

- The licence size limit (see Environment) is reported as `unsupported`, which the
  evaluator records as `unsupported_capability`. Enumeration adds rows of its own: two constraints pinning the objective,
  one no-good per extra solution, and per general-integer output variable up to two
  binaries and two indicator constraints.
- With `solution_limit > 1`, any continuous variable under an output is `unsupported`.
- A `tupledict` from `addVars` is a dict, which the runner walks as one. Keyed by tuples
  it crashes serialisation (`execution_error`, not `invalid_output`); keyed by ints it
  becomes a JSON object (`invalid_output`). Return lists:
  `[[x[i, j] for j in range(m)] for i in range(n)]`.
- An `MLinExpr` or a general expression (`gp.abs_`, `gp.max_`, ...) is not an accepted
  leaf (`execution_error`): give a list of `LinExpr`, or the variable the general
  constraint defines.
- The no-good is over the variables an output is built from, not its value: an output
  expression over many variables makes the runner re-solve through every assignment
  with the same value. Declare such an output as its own integer variable.

## Skeleton

The frame of an optimisation submission; the model goes where the comment says. A complete submission is the pilot fixture
[tests/fixtures/model_gurobipy.py](../../../tests/fixtures/model_gurobipy.py).

```python
import gurobipy as gp
from gurobipy import GRB


def create_model(instance):
    """<What the problem is.>"""
    n = instance["n"]  # <what the field holds>
    model = gp.Model("<problem>")
    # x[i]: <the declared output>
    x = [model.addVar(lb=0, ub=n - 1, vtype=GRB.INTEGER, name=f"x_{i}") for i in range(n)]
    # ... the model: constraints with `model.addConstr(...)`, and for an optimisation
    # `model.setObjective(expr, GRB.MINIMIZE)` (or `GRB.MAXIMIZE`)
    return model, {"x": x}
```

## Standalone run

The header (the first lines of the file) and the run block (the last):

```python
# <problem>: a Gurobi (Python) model from DCP Rosetta.
# Download the `<problem>.json` instances from the model's page:
#   https://dcp-bench.github.io/DCP-Rosetta/problems/<problem>.html
# Then run it on the first instance (after `pip install gurobipy numpy`;
# the licence that comes with pip allows models up to 2000 variables and constraints):
#   python <problem>.py <problem>.json
```

```python
if __name__ == "__main__":
    import json
    import sys
    import numpy as np

    instances = json.load(open(sys.argv[1]))
    index = 0 if len(sys.argv) <= 2 else int(sys.argv[2])

    model, outputs = create_model(instances[index])
    model.Params.OutputFlag = 0  # no solver log
    model.Params.MIPGap = 0  # prove the optimum; the default stops within 0.01% of it
    model.optimize()

    if model.Status == GRB.OPTIMAL:  # a proven optimum
        print("Objective value:", round(model.ObjVal))
        # a variable's value is var.X, an expression's is expr.getValue(); both read through LinExpr
        value = np.vectorize(lambda out: round(gp.LinExpr(out).getValue()))
        for name, output in outputs.items():
            print(name, "=", value(output))
    else:
        print("No solution, Gurobi status", model.Status)  # 3 infeasible, 4 infeasible or unbounded
```

Every model carries this header and run block, with `<problem>` replaced by the
problem id, so a reader can run it with gurobipy and numpy: the header as the first lines,
the run block as the last, the model between them. The runner loads the file as module
`candidate`, so the block never runs during evaluation.

The run block sets `MIPGap` to 0 as the runner does (the default stops within 0.01% of the
optimum and still reports `OPTIMAL`). A satisfaction model's block leaves out the `MIPGap`
line and the objective line, and its status comment reads `# a solution` (Gurobi also
returns `GRB.OPTIMAL` for a model with no objective that has a solution). The status code
printed otherwise is 3 for infeasible, and 4 when presolve could not tell infeasible from
unbounded. `numpy.vectorize` over `round(gp.LinExpr(out).getValue())` reads a variable, a
linear expression or a number inside lists of any depth; it fails on a `QuadExpr`, an empty
list, a ragged list, a `tupledict` and an `MVar` (give `.tolist()`), so keep each output a
rectangular list.

The licence that comes with `pip install gurobipy` prints its banner when the first model
is created and refuses a model above 2000 variables or 2000 linear constraints; the header
says so.

A problem whose instance file is empty (`bench/dataset/<problem>/<problem>.json` is `[]`) has
all its data fixed by the statement. Its header is

```python
# <problem>: a Gurobi (Python) model from DCP Rosetta.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/<problem>.html
# Run it (after `pip install gurobipy numpy`; the licence that comes with pip allows models
# up to 2000 variables and constraints) with:
#   python <problem>.py
```

and its run block is the one above with `import json` and `import sys` and the two lines that
read the instance file removed, and `create_model({})` in place of `create_model(instances[index])`.
