# hermax: how this integration realises the submission contract

Read [the submission contract](../../CONTRACT.md) first; this file only says how hermax
(Python, MaxSAT) expresses it. Runner: [run.py](run.py), which takes `emit`, `finish` and
`mapped` from [runner/runtime.py](../../../runner/runtime.py) and does its own solving.

## Submission file

One Python file, `model.py`. It may import `hermax` (which brings `pysat`) and the
standard library; nothing else is installed, and no other file of yours is staged.

## Entrypoint

```python
def create_model(instance) -> tuple[hermax.model.Model, dict] | tuple[hermax.model.Model, dict, objective]:
```

The runner imports the file as module `candidate` and calls `create_model(instance)` once.
A satisfaction problem returns `(model, outputs)` with `model` a `hermax.model.Model`; an
optimisation returns `(model, outputs, objective)`, with `objective` as in
[Objective](#objective). Anything the module prints goes to stderr.

Models retained before the rename name it `build(instance)`; the runner still accepts that
name. Write `create_model`.

## Instance

`instance` is the JSON object as a plain Python `dict`: integers, Booleans, strings, and
nested `list`s, 0-based.

## Outputs

`outputs` is a non-empty `dict` mapping each declared output name to variables of the
model, or nested `list`s/`tuple`s of them:

- a `Literal` (from `m.bool`) is reported as `true`/`false`, an `IntVar` as an `int`;
- a vector or matrix (`m.bool_vector`, `m.int_matrix`, ...) may be given whole and is
  decoded by hermax into nested lists;
- a linear expression (`PBExpr`, or a single weighted literal `Term`) with integer
  coefficients is decoded by hermax (`result[expr]`, since 1.2.9). This is how an output too wide for one `IntVar`
  is declared, e.g. `sum(10**(9-i) * digit[i])` over 0..9 IntVars.

Plain Python values (`int`, `bool`) are not accepted (`execution_error`).

## Objective

The cost the solver minimises is the model's `m.obj`: `m.obj += expr`, where `expr` is a
literal, an `IntVar`, a linear expression or a sum of these. The runner always minimises
it and reads only whether one exists: a model without soft clauses (`result.cost` is
None) is a satisfaction problem.

That cost is what the solver optimises, not what the runner reports. An optimisation also
returns the **problem's own objective as the third value, `objective`**: in the problem's
terms and direction (constant included), as an `IntVar`, a `Literal` (1 when true), a
linear expression (`PBExpr`, `Term`) or an `int`; anything `result[...]` decodes to an
integer. The runner reports `result[objective]` on each solution as its `objective`, which
the evaluator compares with the reference's optimum. For a minimisation given to `m.obj`
as is, it is the same expression (`m.obj += makespan`, return `makespan`); for a
maximisation, `m.obj += -profit` and return `profit`.

Failures, all `execution_error`: an optimisation (`result.cost` not None) without
`objective`, refused after the first solve and before any solution is emitted; an
`objective` of another type, refused before solving; and two optima of the same cost whose
`objective` values differ, which means the expression and `m.obj` disagree (the status
names both values). An expression that agrees with `m.obj` but is scaled, offset or
negated is caught by the evaluator as `objective_mismatch`. A satisfaction model may
return `objective` too; it is then reported but not checked.

## Solving

- The runner calls `model.solve(time_limit=left)` with hermax's defaults and forces no
  other setting: a model with soft clauses goes to hermax's CoreTrail, a hard-only model
  to PySAT's Glucose 4 (`g4`).
- Status: `optimum`, or `sat` without soft clauses, is an answer; `unsat` is `unsat`
  (`complete` once something was emitted); `interrupted`, `interrupted_sat` and `unknown`
  are `timeout`; `interrupted_sat` with an objective first reports its model as a final
  `incumbent` (below); `error` and any other status
  are `error`.
- Enumeration adds one blocking clause per answer over every `Literal` and `IntVar` under
  the declared outputs, including those a `PBExpr`/`Term` output sums (`x != v` per
  `IntVar`, the flipped literal per `Literal`), and re-solves. A repeated output value is
  re-solved, not emitted. It stops with `complete` on `unsat`, when nothing is left to
  block, or, for an optimisation, at the first answer whose cost exceeds the first one.
- Each solution record carries `objective`, `result[objective]` (when one was returned).
  Only proven optima are `solution` records. The one `incumbent` record is the best model
  found when the time limit interrupts a search (`interrupted_sat`) before the proof: its
  `objective` and the declared outputs as `values`, then `timeout`. It is checked as an
  improving solution, not accepted as an answer. hermax reports no improving solutions during
  the search, so there are no other incumbents.
- Time: one deadline from the runner's start; each solve gets the time left (the best model is reported after it, in the evaluator's slack), and an
  expired deadline before a solve is `timeout`. There is no SIGALRM, so `create_model`
  itself is unbounded until the evaluator stops the container (`execution_timeout`).

## Compilation

None.

## Environment

Image `dcp-eval/hermax:v1`: Python 3.12.11 (`/usr/local/bin/python`), hermax 1.3.6 with
python-sat 1.9.dev26 (and `six`); the standard library (`json` included) and nothing else.
`Model.solve` defaults to CoreTrail (since 1.3.0) for soft clauses and Glucose 4.1 otherwise, which is what
`metadata.json` names. No licence, no environment variables of note, no
network in the container. For an ad hoc run, `--entrypoint sh` bypasses
`/opt/runner/run.py`.

## Traps

- With `solution_limit > 1`, an output expression must sum only literals and `IntVar`s:
  a derived integer such as `x // 3` inside it cannot be blocked (`execution_error`).
  Tie it to an `IntVar` first.
- Because enumeration blocks the literals and variables an expression output sums, every
  other combination with the same total costs a re-solve.
- A `Literal` output is reported as a Boolean. For an output the brief declares as a
  0/1 integer, use `m.int(name, 0, 1)`.

## Skeleton

The frame of an optimisation submission; the model goes where the comment says. A
satisfaction model returns `m, outputs` and adds nothing to `m.obj`. A complete submission is the pilot fixture
[tests/fixtures/model_hermax.py](../../../tests/fixtures/model_hermax.py).

```python
from hermax.model import Model


def create_model(instance):
    """<What the problem is.>"""
    n = instance["n"]  # <what the field holds>
    m = Model()
    x = [m.int(f"x_{i}", 0, n - 1) for i in range(n)]  # <the declared output>
    # ... the model: constraints with `m &= ...`, the cost to minimise with `m.obj += ...`
    return m, {"x": x}, objective
```

## Standalone run

The header (the first lines of the file) and the run block (the last):

```python
# <problem>: a hermax (Python) model from DCP Rosetta.
# Download the `<problem>.json` instances from the model's page:
#   https://dcp-bench.github.io/DCP-Rosetta/problems/<problem>.html
# Then run it on the first instance (after `pip install hermax`):
#   python <problem>.py <problem>.json
```

```python
if __name__ == "__main__":
    import json
    import sys

    instances = json.load(open(sys.argv[1]))
    index = 0 if len(sys.argv) <= 2 else int(sys.argv[2])

    model, outputs, objective = create_model(instances[index])
    result = model.solve()

    if result.ok:  # optimum, sat, or a best solution found before a time limit
        for name, output in outputs.items():
            print(name, "=", result[output])
        print("objective =", result[objective])
    else:
        print("No solution:", result.status)
```

Every model carries this header and run block (for a satisfaction model the run block
unpacks `model, outputs = create_model(...)` and prints no objective), with `<problem>`
replaced by the problem id, so a reader can run it with nothing but `pip install hermax`: the header as the
first lines, the run block as the last, the model between them. The runner loads the file
as module `candidate`, so the block never runs during evaluation.

A problem whose instance file is empty (`bench/dataset/<problem>/<problem>.json` is `[]`)
has all its data fixed by the statement. Its header and run block are:

```python
# abbots_puzzle: a hermax (Python) model from DCP Rosetta.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/abbots_puzzle.html
# Run it (after `pip install hermax`) with:
#   python abbots_puzzle.py
```

```python
if __name__ == "__main__":
    model, outputs = create_model({})
    result = model.solve()

    if result.ok:  # optimum, sat, or a best solution found before a time limit
        for name, output in outputs.items():
            print(name, "=", result[output])
    else:
        print("No solution:", result.status)
```

## Seed

The request may carry an optional integer `seed` (see [evaluation/README.md](../../../evaluation/README.md)). Not honoured. The solvers hermax 1.3.6 selects here (PySAT's Glucose 4 for hard clauses only, CoreTrail with soft clauses) expose no seed or random option through `Model.solve`, so the request's `seed` is ignored and runs are as deterministic as the solvers are.
