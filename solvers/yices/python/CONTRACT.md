# yices_python: how this integration realises the submission contract

Read [the submission contract](../../CONTRACT.md) first; this file only says how Yices (Python)
expresses it. Yices has no optimiser in its API, so this integration is satisfaction-only: it
is given no problem with an objective (`optimization` is false in [metadata.json](metadata.json),
and those problems are listed in `generation/blockers.json`). Runner: [run.py](run.py), which
imports `emit`, `finish`, `flatten` and `mapped` from
[runner/runtime.py](../../../runner/runtime.py) and has its own loader, solve and enumeration
loop.

## Submission file

One Python file, `model.py`. It may import `yices` (the official Python bindings) and the
standard library; nothing else is installed (no NumPy), and no other file of yours is staged.
The standalone run block imports `numpy`, which is fine: the runner never executes it.

## Entrypoint

```python
def create_model(instance) -> tuple[yices.Context, dict]:
```

It must return a pair `(context, outputs)`: `context` a `yices.Context` with the constraints
asserted (`assert_formula` / `assert_formulas`), not yet checked. The runner imports the file
as module `candidate` and calls `create_model(instance)` once; anything the module prints goes
to stderr. A third element, such as an objective, is an `error`
(`... yices_python is satisfaction-only and takes no objective`).

Models retained before 2026-12-09 name it `build(instance)` and return `(formulas, outputs)`,
with `formulas` a list or tuple of Boolean Yices terms (or a single one), and select a logic
with an optional module-level string `LOGIC` (`"QF_NIA"`). The runner still accepts that form:
it asserts the formulas in `Context()`, or, with `LOGIC`, in a context built from
`Config().default_config_for_logic(LOGIC)`; a Python `bool` among the formulas is an `error`
(`... is a Python bool, not a Boolean Yices term`). Write `create_model` and the form above.

## Instance

`instance` is the JSON object as a plain Python `dict`: integers, Booleans, strings, and
nested `list`s, 0-based.

## Outputs

`outputs` is a non-empty `dict` mapping each declared output name to an integer or Boolean
Yices term, or a nested list/tuple of these with the declared shape. After a satisfiable check
each leaf is read with `Model.from_context(context, 1).get_value(term)`: a Boolean comes back
as `True`/`False`, an integer as a Python `int`. Give a fixed value as a term
(`Terms.integer(v)`, `Terms.true()`); the runner also passes a Python `bool` leaf through
unchanged, but the standalone run block cannot read one, and a Python `int` leaf is always
read as a term handle. Before solving, a leaf that is not an int handle, or a term that is
neither Boolean nor integer (a real, a bit-vector), is an `error` naming the problem. Values
must fit in 64 bits (`2**40` is fine); a larger one reads back as a float and is an `error`.

## Objective

None. Yices has no optimiser, so this integration declares no objective: a satisfaction
problem declares none, and an optimisation problem is out of scope.

No incumbents either: there is no optimisation search whose improving solutions could be
reported (`optimization` is false), and the runner adds none of its own.

## Solving

- Context: the runner checks the returned context itself, so its configuration (the logic
  chosen through a `Config`, such as `QF_NIA`) is the model's. It sets nothing on it (no
  parameters, no random seed).
- Time: `execution_timeout` is measured from the start of `solve`, including `create_model`.
  Each `check_context` gets **all the time left** (`check_context(timeout=left)`).
  `INTERRUPTED` gives `timeout`; `UNKNOWN` gives `timeout` when the deadline has passed,
  otherwise `error` (`yices returned unknown`).
- Enumeration: on the same context, each model is emitted, then a no-good (the disjunction
  of `leaf != value` over every distinct non-constant output leaf, a Boolean leaf negated or
  not) is asserted with `assert_formula` and the context is checked again. `UNSAT` gives
  `complete` after at least one solution (`unsat` if there was none); `limit` once
  `solution_limit` is reached. A repeated assignment of the leaves is skipped, not counted.
- Exceptions raised while building or solving map to `error` with the message as the
  detail: bare for `ValueError` and `YicesException` (which carries Yices's own text, such as
  `The function yices_assert_formulas failed because: the context does not support
  non-linear arithmetic`), `Type: message` otherwise. `TimeoutError` is `timeout`, whatever
  raised it.
- Backstop: a `SIGALRM` at `execution_timeout + 5` s becomes `timeout`.

## Compilation

None.

## Environment

Image `dcp-eval/yices_python:v1`, built `FROM python:3.12.11-slim-bookworm` (pinned by
digest). Yices 2.7.0 built from source with MCSAT (libpoly 0.2.1, CUDD 3.0.0) under
`/opt/yices`, registered with `ldconfig`; Python 3.12.11 at `/usr/local/bin/python`; the
`yices` bindings 1.1.6 from PyPI, installed from the hashed lock
[requirements.txt](requirements.txt). Nothing else besides pip: the shared
`runner/requirements.txt` stack is not installed, so NumPy is not available. No edition or
size limits (Yices is GPL-3.0).

Inside the container: no network, a read-only filesystem except `/tmp`, user 65534, the
submission and `request.json` under `/input`. The image's entrypoint is the runner
(`python /opt/runner/run.py`). The runner points file descriptor 1 at stderr, so a `print`
or a C-level print from libyices cannot corrupt the protocol.

## Traps

- Return the context unchecked and usable: one configured with `mode` `one-shot` fails at the
  first no-good (`operation not supported by the context`), and one left `INTERRUPTED` by a
  check of the model's own fails too (`the context state does not allow operation`); both
  are an `error` with Yices's message.
- An output no constraint bounds is enumerated over its whole (unbounded) integer domain, so
  enumeration does not stop at `solution_limit` in a useful way.

## Skeleton

The frame of a submission; the model goes where the comment says. The pilot fixture [tests/fixtures/model_yices.py](../../../tests/fixtures/model_yices.py)
is a complete one.

```python
from yices import Context, Terms, Types


def create_model(instance):
    """<What the problem is.>"""
    n = instance["n"]  # <what the field holds>
    x = [Terms.new_uninterpreted_term(Types.int_type(), f"x_{i}") for i in range(n)]  # <the declared output>
    context = Context()
    # ... the model: constraints with `context.assert_formulas([...])`
    return context, {"x": x}
```

## Standalone run

The header (the first lines of the file) and the run block (the last):

```python
# <problem>: a Yices (Python) model from DCP Rosetta.
# Download the `<problem>.json` instances from the model's page:
#   https://dcp-bench.github.io/DCP-Rosetta/problems/<problem>.html
# Then run it on the first instance (after installing the Yices 2 library, see
# https://yices.csl.sri.com, and `pip install yices numpy`):
#   python <problem>.py <problem>.json
```

```python
if __name__ == "__main__":
    import json
    import sys
    import numpy as np
    from yices import Model, Status

    instances = json.load(open(sys.argv[1]))
    index = 0 if len(sys.argv) <= 2 else int(sys.argv[2])

    context, outputs = create_model(instances[index])
    status = context.check_context()

    if status == Status.SAT:
        model_value = np.vectorize(Model.from_context(context, 1).get_value)  # make it work on nested terms
        for name, output in outputs.items():
            print(name, "=", model_value(output))
    else:
        print("No solution:", Status.name(status))
```

Every model carries this header and run block, with `<problem>` replaced by the
problem id, so a reader can run it with Yices and numpy: the header as the first lines, the
run block as the last, the model between them. The runner loads the file as module
`candidate`, so the block never runs during evaluation.

A problem whose instance file is empty (`bench/dataset/<problem>/<problem>.json` is `[]`)
has all its data fixed by the statement. Its header names no instance file
(`# Run it (after ...) with:` / `#   python <problem>.py`), and its run block replaces the
three lines that read the instance with `context, outputs = create_model({})`.
