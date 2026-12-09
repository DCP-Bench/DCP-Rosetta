# optalcp_python: how this integration realises the submission contract

Read [the submission contract](../../CONTRACT.md) first; this file only says how OptalCP
(Python API) expresses it. Runner: [run.py](run.py), which takes only `emit`, `finish`,
`flatten` and `mapped` from [runner/runtime.py](../../../runner/runtime.py) and does its own
solving.

Checked on 2026-11-09 with the academic edition 2026.11.0, bound at run time: the readiness
checks pass, at protocol 2.

## Submission file

One Python file, `model.py`. It may import `optalcp` and the standard library. No other file
of yours is staged.

## Entrypoint

```python
def create_model(instance) -> tuple[optalcp.Model, dict]:
```

The runner imports the file as module `candidate` and calls `create_model(instance)` once
(`build(instance)` is accepted too, when there is no `create_model`). It must return a
2-tuple `(model, outputs)` with `model` an `optalcp.Model`. Anything the module prints goes
to stderr.

## Instance

`instance` is the JSON object as a plain Python `dict`: integers, Booleans, strings, and
nested `list`s, 0-based.

## Outputs

`outputs` is a non-empty `dict` mapping each declared output name to:

- an `optalcp.IntVar` or `optalcp.BoolVar`, read as `solution.get_value(var)`: an integer, or
  a Boolean for a `BoolVar`;
- a Python `bool` or integer (or a NumPy integer), reported as is;
- a nested `list` or `tuple` (or NumPy array) of these, with the declared shape.

An expression (`x + y`, `x == 1`) is not read: it is `error` ("reify an expression into a
variable"). A declared variable with no value in the solution is also `error`.

## Objective

Call `model.minimize(expr)` or `model.maximize(expr)` once. The runner records the call (it
wraps both methods before the submission runs), so the last call decides the objective. No
call is a satisfaction problem.

## Objective values and incumbents (protocol 2)

Every solution of an optimisation carries `objective`: the proven optimum, which is the value of
the expression the submission passed to `minimize` or `maximize` (OptalCP reports the model's own
value, in its own direction; the runner only turns it into an integer, and an objective that is not
integral is `error`). During the first solve, the one that runs to the proof, the runner hands the
solve to `optalcp.Solver` with an `on_solution` callback, and writes each improving objective as an
`incumbent` with OptalCP's `solve_time` (seconds since the search started). The proven optimum ends
the incumbents if it was not reported already.

## Solving

Each solve is `model.solve({...})` with the parameters the runner forces:

- `timeLimit` = the seconds left of `execution_timeout` (measured from the start of the run,
  including `create_model`);
- `nbWorkers` = 1, with `searchType` = `FDS` (failure-directed search): a lone worker of OptalCP's
  default portfolio runs LNS only and never proves optimality;
- `verifySolutions` = true;
- `solutionLimit` = 1, except for the first solve of an optimisation, which runs to its proof.

Status, from `result.solution` and `result.proof`:

| Solution | `proof` | Status |
|---|---|---|
| none | true | `unsat` on the first solve, `complete` after a solution |
| none | false | `timeout` |
| some, objective set, first solve | false | `timeout` ("Candidate optimum was not proven") |
| some | any | a solution (see below) |

Enumeration: after the first solution of an optimisation the objective is pinned to
`result.objective` (`model.enforce(objective == value)`), so only optimal assignments follow.
Each solution emitted is then ruled out by a no-good over the declared output variables
(`model.enforce(var1 != v1 or var2 != v2 or ...)`), and the model is solved again. A repeated
output value is not emitted twice. `solution_limit` stops the search with `limit`.

The submission cannot set solver parameters: the runner's values override any it sets.

## Compilation

None.

## Environment

Image `dcp-eval/optalcp_python:v1` (`python:3.12.11-slim-bookworm`, Python 3.12.11 at
`/usr/local/bin/python`). The image holds the OptalCP Python API only, installed from
the source archive of tag v2026.11.0, from the hashed [requirements.txt](requirements.txt)
(`optalcp` 2026.11.0). It holds no
solver binary and no licence, and the Preview edition is not installed.

The solver is a licensed install that the evaluator binds read-only at
`/run/licence/optalcp` (`licence.kind` `directory`), with `PYTHONPATH=/run/licence/optalcp`.
The API finds a licensed binary through its `optalcp_bin` (full) or `optalcp_bin_academic`
package on that path, in that order (`OPTALCP_SOLVER` overrides both, and is not set here).
The mounted install must hold the package directory itself, as `pip install --target` makes
it, and be readable by the container's user (65534): see [LICENCE.md](../LICENCE.md).

Without that install the run reports `error` with `OptalCP solver not found: no OptalCP
edition is bound to this run`. The licence declaration lists that message under `errors`,
so the evaluator reports `licence_unavailable`. A machine with no licence configured stops
before the container starts with the same reason.

Inside the container: no network, a read-only filesystem except `/tmp`, user 65534, the
submission and `request.json` under `/input`. The image's entrypoint is the runner
(`python /opt/runner/run.py`); for an ad hoc run override it, e.g. `docker run --rm
--network none --entrypoint sh dcp-eval/optalcp_python:v1 -c '...'`.

## Traps

- The Preview edition, which is free, reports only objective values: every variable is
  absent from its solutions (`is_present` false, `get_value` None). Probed on 2026-11-04 with
  the preview wheel 2026.4.0 in a throwaway container. Solutions are needed for every
  instance, so Preview cannot serve this integration, and it is not in the image.
- The solver writes its log to the process's standard output, so the runner gives the JSONL
  protocol its own copy of fd 1 and sends fd 1 to stderr.
- `Model.solve` takes no `printLog` argument; the log cannot be turned off from Python here.
- A float objective and a non-integer declared output are not checked by the runner; an
  error from the API surfaces as `error` with the API's message.
- An objective set only inside a helper function is still recorded: the wrapper sees every
  `minimize`/`maximize` call on any `Model`.

## Skeleton

The frame of a submission; the model goes where the comment says. A complete submission is
the pilot fixture [tests/fixtures/model_optalcp.py](../../../tests/fixtures/model_optalcp.py).

```python
"""<problem>: <what the problem is>."""
import optalcp as cp


def create_model(instance):
    n = instance["n"]  # <what the field holds>
    model = cp.Model()
    x = [model.int_var(0, n - 1, name=f"x_{i}") for i in range(n)]  # <the declared output>
    # ... the model: constraints with `model.enforce(...)`, and for an optimisation
    # `model.minimize(expr)` or `model.maximize(expr)`; no `model.solve()`
    return model, {"x": x}
```
