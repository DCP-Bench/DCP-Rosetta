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
use; `name` and `note` may be present. Turn the data into didppy tables
(`model.add_int_table(...)`) or use it in Python while building transitions.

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
  initial beam 1); the submission cannot change these. So design the state graph to be
  acyclic and layered (every transition progresses towards a base case) and add a valid,
  tight dual bound: CABS proves optimality only when its beam closes, which a dual bound
  of `0` makes slow.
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
  size 4`). Size object types and tables from the data.
- An invalid dual bound (above the remaining cost of a minimisation, below the remaining
  value of a maximisation) or a false `less_is_better` on a resource variable lets CABS
  prune the optimum and still claim it: the evaluator then reports
  `suboptimal_solution`. When in doubt, drop the bound or the resource flag and compare.
- Output conventions are decoded, not constrained: `decode` must produce every declared
  output from the transitions alone (a value the DP never chose, such as the position of
  an item that was not placed, must still follow the description's convention).
- A problem whose answer is not a sequence of choices with an additive, max or min
  objective (a pure feasibility puzzle over many interacting constraints) may need a
  state too large to search; the runner cannot help, so expect `execution_timeout` or
  `memory_limit` there.

## Example

The pilot fixture, [tests/fixtures/model_didp.py](../../../tests/fixtures/model_didp.py),
a complete submission:

```python
# tiny: a DIDP model from DCP Rosetta, the pilot fixture of didp_python.
# Run it (after `pip install didppy`) on an instance file with:
#   python model_didp.py tiny.json

import didppy as dp


def create_model(instance):
    """Choose x and y in 0..n with x + y = n; when optimize is set, x + y >= n
    with x + y as small as possible. DP: choose x, then y; the state is the
    stage and the sum so far."""
    n = instance["n"]                # the largest value of x and y
    optimize = instance["optimize"]  # true: minimise x + y

    model = dp.Model(maximize=False)
    stage = model.add_object_type(number=3)
    # i: 0 while choosing x, 1 while choosing y, 2 when done
    i = model.add_element_var(object_type=stage, target=0)
    # total: x + y of the values chosen so far
    total = model.add_int_var(target=0)

    # Give the variable of this stage the value k; an optimisation pays k.
    for k in range(n + 1):
        model.add_transition(dp.Transition(
            name=f"{k}",
            cost=(k if optimize else 0) + dp.IntExpr.state_cost(),
            preconditions=[i < 2],
            effects=[(i, i + 1), (total, total + k)],
        ))
    # Both chosen, and the sum meets the requirement.
    model.add_base_case([i == 2, total >= n if optimize else total == n])
    # The cost still to come is at least 0 (minimising), at most 2n (maximising).
    model.add_dual_bound(2 * n if model.maximize else 0)

    def decode(transitions):
        x, y = (int(t.name) for t in transitions)
        return {"x": x, "y": y}

    return model, decode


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

## Standalone run

Every model starts with a header and ends with a run block like the example's, with
`tiny` replaced by the problem id. The runner loads the file as module `candidate`, so the
block never runs during evaluation. The header:

```python
# knapsack: a DIDP model from DCP Rosetta.
# Download the `knapsack.json` instances from the model's page:
#   https://dcp-bench.github.io/DCP-Rosetta/problems/knapsack.html
# Then run it on the first instance (after `pip install didppy`):
#   python knapsack.py knapsack.json
```

The run block is the example's. In a model whose costs use `dp.max` (or `dp.min`, `*`),
the block passes the same operator the runner infers:
`dp.CABS(model, f_operator=dp.FOperator.Max, quiet=True)`. A satisfaction model leaves out
the `objective =` line. For a problem whose instance file is `[]`, the header names no
instance file (`#   python abbots_puzzle.py`) and the block calls `create_model({})`.
