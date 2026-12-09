# cvc5_python: how this integration realises the submission contract

Read [the submission contract](../../CONTRACT.md) first; this file only says how cvc5 (Python)
expresses it. cvc5 has no optimiser, so this integration is satisfaction-only: it is given
no problem with an objective (`optimization` is false in [metadata.json](metadata.json), and
those problems are listed in `generation/blockers.json`). Runner: [run.py](run.py), which imports `emit`, `finish`, `flatten` and
`mapped` from [runner/runtime.py](../../../runner/runtime.py) and has its own loader, solve
and enumeration loop.

## Submission file

One Python file, `model.py`. It may import `cvc5.pythonic` (and `cvc5` itself) and the
standard library; nothing else is installed (no NumPy), and no other file of yours is
staged. The standalone run block imports `numpy`, which is fine: the runner never executes
it.

## Entrypoint

```python
def create_model(instance) -> tuple[cvc5.pythonic.Solver, dict]:
```

It must return a pair `(solver, outputs)`: `solver` a `cvc5.pythonic.Solver` with the
constraints added by `solver.add(...)`. From the Solver the runner takes its assertions, its
logic and the options set on it (see [Solving](#solving)). The runner imports the file as
module `candidate` and calls `create_model(instance)` once. Anything the module prints goes
to stderr. A third element, such as an objective, is an `error`.

Models retained before 2026-10-30 name it `build(instance)` and return
`(constraints, outputs)`, with `constraints` a `cvc5.pythonic.Solver`, a list or tuple of
Boolean expressions, or a single one. The runner still accepts that form; write
`create_model` and the form above.

## Instance

`instance` is the JSON object as a plain Python `dict`: integers, Booleans, strings, and
nested `list`s, 0-based.

## Outputs

`outputs` is a non-empty `dict` mapping each declared output name to an Int- or
Bool-sorted pythonic expression, or a nested list/tuple of these with the declared shape.
The standalone run reads each leaf with `model.eval`, which fails on a plain Python integer
or Boolean, so give a fixed value as `c5.IntVal(...)` or `c5.BoolVal(...)` (the runner
itself also accepts the plain value and passes it through unchanged). After the solver finds
a model, each leaf is read with `model.eval(e)`: a Boolean comes back
as `true`/`false`, an integer as its `as_long()`. Any other sort (a `Real`, a string) raises
and is reported as `execution_error`.

## Objective

None. cvc5 has no optimiser, so this integration declares no objective: a satisfaction
problem declares none, and an optimisation problem is out of scope.

No incumbents either: there is no optimisation search whose improving solutions could be
reported (`optimization` is false), and the runner adds none of its own.

## Solving

- Solvers: the runner never checks the Solver `create_model` returns. It solves on fresh pythonic
  Solvers that carry the returned Solver's assertions, its logic (set when the native
  solver has one, `isLogicSet()`, as `SolverFor(logic)` and `solver.setLogic(...)` do)
  and every option whose `getOptionInfo(name)["setByUser"]` is true, copied with
  `set(name, getOption(name))`. The runner owns `tlimit-per`, `tlimit`, `incremental` and
  `produce-models`: values a model sets for these are not copied, `incremental` and
  `produce-models` stay on. Constraints given as a list, or a plain `Solver()` with no
  options, are solved on `c5.Solver()` under cvc5's default logic.
- Time: `execution_timeout` is measured from the start of `solve`, including `create_model`. Each
  solver check gets **all the time left** (cvc5 option `tlimit-per`, in ms, set before each
  check); a later check in the enumeration can therefore run out, which gives `timeout`.
- Enumeration: one incremental solver over the constraints. Each model is emitted, then
  `Or(leaf != value)` over every declared output leaf that is not a Python constant is
  asserted, and the solver checks again. `unsat` gives `complete` after at least one
  solution (`unsat` if there was none); `limit` once `solution_limit` is reached.
- `unknown`: cvc5 reason `TIMEOUT` maps to `timeout`. Any other reason (for example
  `INCOMPLETE`, which cvc5 gives for nonlinear arithmetic it cannot decide) maps to `error`
  with `cvc5 returned unknown: <reason>` as the detail.
- Exceptions raised while building or solving map to `error` with the exception's own
  message as the detail. This covers a logic the model does not fit: a product of two
  unknowns under `SolverFor("QF_LIA")` raises at the first check with `A non-linear term
  was asserted to arithmetic in a linear logic.`
- Backstop: a `SIGALRM` at `execution_timeout + 5` s becomes `timeout`.

## Compilation

None.

## Environment

Image `dcp-eval/cvc5_python:v1`, built `FROM python:3.12.11-slim-bookworm` (pinned by
digest, as in `solvers/z3_python`). Python 3.12.11 at `/usr/local/bin/python`, the `cvc5`
wheel 1.4.2 from PyPI (`cvc5.__version__` is `1.4.2`), and nothing else besides pip. The
shared `runner/requirements.txt` stack is not installed, so NumPy is not available (the
standalone run block imports it, but the runner never executes that block). The JSON
library is the standard library's `json`. No edition or size limits.

Inside the container: no network, a read-only filesystem except `/tmp`, user 65534, the
submission and `request.json` under `/input`. The image's entrypoint is the runner
(`python /opt/runner/run.py`).

## Traps

- Use `cvc5.pythonic`, not the native `cvc5` API: the runner and the pythonic `Solver` are
  the only interface it supports.
- `set("timeout", ...)` is rejected (`unrecognized option: timeout.`). Use `tlimit-per`.
- A `tlimit-per`, `tlimit`, `incremental` or `produce-models` value set on the returned
  Solver is dropped without a message; the runner sets its own. Other options and the logic
  are kept, so a wrong logic fails the run: `SolverFor("QF_LIA")` with a product of two
  unknowns is `error`, and `SolverFor("QF_UF")` over integers is `error` (`The logic was
  specified as QF_UF, which doesn't include THEORY_ARITH, ...`). An option that limits work,
  such as `rlimit-per`, ends a check with `unknown` / `RESOURCEOUT`, which is `error`.
- Options and the logic must be set before the first `add`: cvc5 refuses both afterwards
  (`invalid call to 'setOption' for option '...', solver is already fully initialized`).
- An output no constraint bounds is enumerated over its whole (unbounded) integer domain,
  so enumeration does not stop at `solution_limit` in a useful way.

## Skeleton

The frame of a submission; the model goes where the comment says.

```python
import cvc5.pythonic as c5


def create_model(instance):
    """<What the problem is.>"""
    n = instance["n"]  # <what the field holds>
    x = [c5.Int(f"x_{i}") for i in range(n)]  # <the declared output>
    solver = c5.Solver()
    # ... the model: constraints with `solver.add(...)`
    return solver, {"x": x}
```

## Standalone run

The header (the first lines of the file) and the run block (the last):

```python
# <problem>: a cvc5 (Python) model from DCP Rosetta.
# Download the `<problem>.json` instances from the model's page:
#   https://dcp-bench.github.io/DCP-Rosetta/problems/<problem>.html
# Then run it on the first instance (after `pip install cvc5 numpy`):
#   python <problem>.py <problem>.json
```

```python
if __name__ == "__main__":
    import json
    import sys
    import numpy as np

    instances = json.load(open(sys.argv[1]))
    index = 0 if len(sys.argv) <= 2 else int(sys.argv[2])

    solver, outputs = create_model(instances[index])
    status = solver.check()

    if status == c5.sat:
        model_eval = np.vectorize(solver.model().eval)  # make it work on nested variables
        for name, output in outputs.items():
            print(name, "=", model_eval(output))
    else:
        print("No solution:", status)
```

Every model carries this header and run block, with `<problem>` replaced by the
problem id, so a reader can run it with cvc5 and numpy: the header as the first lines, the
run block as the last, the model between them. The runner loads the file as module
`candidate`, so the block never runs during evaluation.

A problem whose instance file is empty (`bench/dataset/<problem>/<problem>.json` is `[]`)
has all its data fixed by the statement. Its header and run block are:

```python
# abbots_puzzle: a cvc5 (Python) model from DCP Rosetta.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/abbots_puzzle.html
# Run it (after `pip install cvc5 numpy`) with:
#   python abbots_puzzle.py
```

```python
if __name__ == "__main__":
    import numpy as np

    solver, outputs = create_model({})
    status = solver.check()

    if status == c5.sat:
        model_eval = np.vectorize(solver.model().eval)  # make it work on nested variables
        for name, output in outputs.items():
            print(name, "=", model_eval(output))
    else:
        print("No solution:", status)
```
