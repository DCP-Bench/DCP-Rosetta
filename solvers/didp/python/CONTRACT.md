# didp_python: how this integration realises the submission contract

Read [the submission contract](../../CONTRACT.md) first; this file only says how DIDP
(didppy, Python) expresses it. Runner: [run.py](run.py).

A DIDP model has no decision variables: its solution is a sequence of transitions. So a
submission hands back the model and a function that turns a transition sequence into the
declared outputs.

## Submission file

One Python file, `model.py`. It may import `didppy` and the standard library; no other
file of yours is staged, and NumPy is not installed.

## Entrypoint

```python
def create_model(instance) -> tuple[dp.Model, Callable[[list[dp.Transition]], dict]]:
```

The runner imports the file as module `candidate` and calls `create_model(instance)` once.
It must return a 2-tuple `(model, decode)`: a `didppy.Model` and a function
`decode(transitions)`. Anything the module prints goes to stderr, not to the result.

## Instance

`instance` is the JSON object as a plain Python `dict`: integers, Booleans, strings, and
nested `list`s, 0-based, ragged lists and mixed rows as they are. Read only the keys you
use; `name` and `note` may be present.

## Outputs

`decode(transitions)` receives the solution's transitions in order (a `list` of
`didppy.Transition`, the copies the solver returns: read `t.name`, or replay them with
`t.apply(state, model)` from `model.target_state`) and returns a non-empty `dict` mapping
each declared output name to an `int`, a `bool`, or a nested `list` of them with the
declared shape. It is plain Python, so values beyond 32 bits are fine. Name each
transition so `decode` can tell what it chose (`f"visit {j}"`, `f"assign {i} {v}"`); the
transitions carry their name, preconditions, effects and cost, nothing else. A float or
string leaf makes the runner raise: `execution_error`.

`decode` is called on the proven-optimal solution, and also on each improving solution
when the request asks for incumbent values, so it must work on any complete solution.

## Objective

The model's path cost is the objective: `dp.Model(maximize=True)` for a maximisation, the
default for a minimisation, integer costs only (`float_cost=True` is `unsupported`). Every
transition's cost must be one of `x + dp.IntExpr.state_cost()`, `x * ...`,
`dp.max(x, ...)`, `dp.min(x, ...)` with one operator for the whole model, or the bare
default (no `cost`, which adds nothing); constants go into a base case cost. The runner
reads the operator from the model and passes it to CABS; a cost of another form, or two
operators mixed, is an `execution_error` naming the transition cost.

The objective is the problem's own value: do not scale, offset or negate it. Each solution
record carries `model.validate_solution(transitions)`, didppy's own recomputation of the
path cost, after checking it equals the cost the solver reported. Costs are 32-bit signed
integers inside didppy; a cost beyond ±2³¹ wraps around silently and the objective is wrong.

A **satisfaction problem** keeps every transition at the default cost (and base cases
without cost): every solution costs 0, the first one found is proven optimal at once, and
its objective (0) is ignored by the evaluator.

## Solving

- Solver: `dp.CABS(model, f_operator=<from the model>, time_limit=<seconds left>,
  quiet=True, threads=1)`, with CABS's defaults otherwise (`keep_all_layers=False`,
  initial beam 1); the submission cannot change these.
- The runner calls `solver.search_next()` until it terminates and reports every improving
  solution as an `incumbent` (its path cost; with `incumbent_values`, also `decode` of its
  transitions). A first solution that the search proves optimal at once is no incumbent.
- Status: `is_optimal` gives one solution record and `limit`; `is_infeasible` gives
  `unsat`; anything else (time limit, a solution not proven optimal) gives `timeout` with
  no solution.
- No enumeration: `enumeration` is `false`, so every evaluation uses `solution_limit=1`
  (the evaluator refuses more as `unsupported_capability`; the runner answers
  `unsupported`).
- Time: CABS gets the seconds left of `execution_timeout`, measured from the start of the
  run (including `create_model`); a `SIGALRM` at exactly `execution_timeout` covers import
  and `create_model` too, and turns into `timeout`.

## Compilation

None.

## Environment

Image `dcp-eval/didp_python:v1` (`python:3.12.11-slim-bookworm`): Python 3.12.11 at
`/usr/local/bin/python`, didppy 0.11.1 (MIT OR Apache-2.0, no licence or size limits),
pinned in [requirements.txt](requirements.txt). JSON is the standard library's `json`.

Inside the container: no network, a read-only filesystem except `/tmp` (512 MB tmpfs, the
working directory, and `HOME`), user 65534, the submission and `request.json` under
`/input`. The runner points file descriptor 1 at stderr before importing the submission,
so neither `print` nor didppy's own logging can corrupt the result stream. The image's
entrypoint is the runner (`python /opt/runner/run.py`); for an ad hoc run override it,
e.g. `docker run --rm --network none --entrypoint python dcp-eval/didp_python:v1 -c '...'`.

## Traps

- A Rust panic inside didppy (a table index or set element out of range, an element
  expression below 0) is `pyo3_runtime.PanicException`, which the runner reports as
  `execution_error` with didppy's message (e.g. `insert at index 7 exceeds fixbitset
  size 4`).
- An optimum CABS claims but missed (an invalid dual bound or resource-variable flag) is
  reported by the evaluator as `suboptimal_solution`.
- Output conventions are decoded, not constrained: `decode` must produce every declared
  output from the transitions alone (a value the DP never chose, such as the position of
  an item that was not placed, must still follow the description's convention).

## Skeleton

The frame of a submission; the model goes where the comment says. A complete submission is the pilot fixture
[tests/fixtures/model_didp.py](../../../tests/fixtures/model_didp.py).

```python
import didppy as dp


def create_model(instance):
    """<What the problem is, and the DP: the state and the transitions.>"""
    n = instance["n"]  # <what the field holds>
    model = dp.Model(maximize=False)  # maximize=True for a maximisation
    # ... the model: state variables, tables, named transitions with their costs,
    # base cases and dual bounds

    def decode(transitions):
        x = [...]  # <the declared output, read off the transitions' names>
        return {"x": x}

    return model, decode
```

## Standalone run

The header (the first lines of the file) and the run block (the last):

```python
# <problem>: a DIDP model from DCP Rosetta.
# Download the `<problem>.json` instances from the model's page:
#   https://dcp-bench.github.io/DCP-Rosetta/problems/<problem>.html
# Then run it on the first instance (after `pip install didppy`):
#   python <problem>.py <problem>.json
```

```python
if __name__ == "__main__":
    import json
    import sys

    instances = json.load(open(sys.argv[1]))
    index = 0 if len(sys.argv) <= 2 else int(sys.argv[2])

    model, decode = create_model(instances[index])
    solution = dp.CABS(model, quiet=True).search()
    if solution.is_optimal:
        for name, value in decode(solution.transitions).items():
            print(name, "=", value)
        print("objective =", solution.cost)
    elif solution.is_infeasible:
        print("No solution")
    else:
        print("No solution proven optimal")
```

Every model starts with this header and ends with this run block, with
`<problem>` replaced by the problem id. The runner loads the file as module `candidate`, so
the block never runs during evaluation. For example, the header:

```python
# knapsack: a DIDP model from DCP Rosetta.
# Download the `knapsack.json` instances from the model's page:
#   https://dcp-bench.github.io/DCP-Rosetta/problems/knapsack.html
# Then run it on the first instance (after `pip install didppy`):
#   python knapsack.py knapsack.json
```

In a model whose costs use `dp.max` (or `dp.min`, `*`),
the block passes the same operator the runner infers:
`dp.CABS(model, f_operator=dp.FOperator.Max, quiet=True)`. A satisfaction model leaves out
the `objective =` line. For a problem whose instance file is `[]`, the header names no
instance file (`#   python abbots_puzzle.py`) and the block calls `create_model({})`.
