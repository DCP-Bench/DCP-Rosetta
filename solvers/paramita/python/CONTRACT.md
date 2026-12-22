# paramita_python: how this integration realises the submission contract

Read [the submission contract](../../CONTRACT.md) first; this file only says how Paramita
(Python, SAT and MaxSAT) expresses it. Runner: [run.py](run.py), which takes only `emit`
and `finish` from [runner/runtime.py](../../../runner/runtime.py) and does its own solving.

## Submission file

One Python file, `model.py`, written against `paramita.modelling`, `paramita.containers`
(paramita 1.2.0) and the standard library; no modelling layer of the integration's own is
installed beside paramita, and no other file of yours is staged. The runner encodes
nothing, so the submission hands over a formula it has encoded itself (see
[Objective](#objective)). Do not create or call a solver in `create_model`: the runner
solves. Code under `if __name__ == "__main__":` never runs in the runner, so it may create
its own solver and import `numpy`.

## Entrypoint

```python
def create_model(instance) -> (tuple[tuple[CnfFormula, DimacsVariablePool], dict]
                               | tuple[tuple[WcnfFormula, DimacsVariablePool], dict, objective]):
```

The runner imports the file as module `candidate` and calls `create_model(instance)` once.
Models retained before 2026-11-02 name it `build(instance)`, which the runner still
accepts by name, but only if it returns the form below; write `create_model`. It must
return exactly `(formula, pool), outputs` for a satisfaction problem and
`(formula, pool), outputs, objective` for an optimisation:

- `formula` is a `paramita.containers.CnfFormula` for a satisfaction problem, or a
  `WcnfFormula` for an optimisation problem;
- `pool` is the `DimacsVariablePool` the model encoded with; the runner decodes with it;
- `outputs` is described below;
- `objective` is the problem's own objective (see [Objective](#objective)).

Anything else is refused with `error` (`execution_error`) and a message naming the form:
a list, a formula without its pool, a formula that is neither class, a pool that is not a
`DimacsVariablePool`, empty `outputs`, an optimisation without `objective`, or an
`objective` that is not one expression. The runner encodes nothing: it copies the clauses into a solver. Anything the
module prints, at import or in `create_model`, goes to stderr.

## Instance

`instance` is the JSON object as a plain Python `dict`: integers, Booleans, strings, and
nested `list`s, 0-based. Every field is there, including ragged or mixed-type ones the
brief lists as unbindable (as parsed JSON) and extra keys (`name`, `note`) to ignore. A
problem without instance fields still receives `instance`.

## Outputs

`outputs` is a non-empty `dict` mapping each declared output name to a leaf or a nested
`list`/`tuple` of leaves. Each is read with `evaluate` over the solver's assignment of
the named Bools, decoded through `pool`. A leaf is one of:

- a `Bool`, or any Boolean expression over Bools (`a & b`, `x + y == n`): reported as a
  JSON Boolean;
- an integer expression over Bools (`sum(w * b) + c`, `1 * b`, `-e`): reported as a JSON
  integer;
- a Python `int` or `bool` constant: reported as is.

Anything else (a string, a float) is an `error` (`execution_error`). An output the
brief declares as an integer must be an integer expression: a cell that is a Bool goes
out as `1 * b`, since a bare Bool is reported as a Boolean.

Integer outputs are computed by the runner in Python integers, not in paramita's 32-bit
`evaluate`: an output beyond 32 bits is exact as long as each coefficient fits in 32 bits
(`sum(10**k * digit_k)` for a ten-digit number is fine). A Bool or Boolean expression
inside such a sum counts as 0 or 1.

## Objective

The runner optimises the formula, not an expression: a `WcnfFormula` with soft clauses is
given to EvalMaxSAT, which **maximises** the satisfied soft weight.
`add_to_weighted_container(objective, subject_to, to_cnf, formula, pool)` puts the
expression to maximise into the soft clauses and the constraints (`subject_to`, one
Boolean expression) into the hard ones, so a model that minimises passes the negated
expression there. A satisfaction model fills a `CnfFormula` with
`add_to_container(subject_to, to_cnf, formula, pool)`; a `WcnfFormula` without soft
clauses is a satisfaction problem too. `CnfFormula` and `WcnfFormula` come from
`paramita.containers`; `Bool`, `DimacsVariablePool`, `to_cnf`, `add_to_container` and
`add_to_weighted_container` from `paramita.modelling`.

The third value returned, `objective`, is separate: the problem's own objective in its own
terms and direction (constant included), as an integer expression over Bools, a Bool (1
when true) or an `int`. The runner evaluates it in Python integers on each optimum and
reports it as the solution's `objective`, which the evaluator compares with the reference's
optimum; it is never optimised. For a maximisation it is usually the expression given to
`add_to_weighted_container`; for a minimisation, the expression whose negation was given.

Refused before the search, as `execution_error`: a `WcnfFormula` with soft clauses
returned without `objective`, and an `objective` that is a list, dict or anything but an
expression, Bool or int. Two optima of the same benefit whose `objective` values differ
also end in `execution_error`: the expression and the soft clauses disagree. An expression
that agrees with the soft clauses but is scaled, offset or negated is caught by the
evaluator as `objective_mismatch`. A satisfaction model may return `objective` too; it is
reported but not checked.

## Solving

- Fixed by the runner: a `CnfFormula` (or a `WcnfFormula` without soft clauses) is solved
  by CaDiCaL 3.0.0, a `WcnfFormula` with soft clauses by EvalMaxSAT 2022. The submission
  cannot change either.
- Satisfaction status: an answer is a solution; unsat before any answer is `unsat`, after
  one `complete`; undecided at the deadline is `timeout`. Reaching the solution limit is
  `limit`, which is not a failure.
- Optimisation status: only a proven optimum is reported; unsat is `unsat`; an optimum not
  proven by the deadline is `timeout`, with nothing reported (`execution_timeout`). There
  are no `incumbent` records, and no best solution at the limit either: this is the one
  integration that cannot report it. EvalMaxSAT 2022 accepts no budget or interrupt, so the
  runner kills the child process that runs it at the deadline, and Paramita exposes a model
  (`model()`, `cost()`) only from a `solve()` that has returned; a solve that returns
  `SATISFIABLE` (a model not proven optimal) is not something this solver gives without a budget.
- Next solution: the runner adds one clause over every Bool named in `outputs`, ruling out
  that combination, and solves again; at the optimum, until the answer is no longer
  optimal. Two assignments that agree on every output count once. Unsat after a blocking
  clause is `complete`, and so is an output that names no Bool. If the enumeration after a
  proven optimum does not finish by the deadline, the run ends as `timeout` and the
  solutions already emitted stand.
- Time: the budget runs from before `create_model`, so encoding spends it. A hang in
  Python (in `create_model`, or while waiting on a solver) at the budget is `timeout`.
- A legacy request is `unsupported`.

## Compilation

None.

## Environment

Image `dcp-eval/paramita_python:v1` (`python:3.12.11-slim-bookworm`): Python 3.12.11
(`/usr/local/bin/python`), paramita 1.2.0 from PyPI, and plugins built from
[paramita-plugins](https://codeberg.org/paramita/paramita-plugins) at commit
`a9c15a0bbaca86e89eaa1cff5d4d62a4218596cb`: the SAT solver Cadical300 (CaDiCaL 3.0.0),
the MaxSAT solver EvalMaxSAT2022, and the PB-to-CNF encoders pblib and pysat. No
compiler is present. The standard library (`json` included) and paramita's own
dependencies; no licence, no size limit, no environment variables of note. The runner
raises the stack limit and Python's recursion limit before loading the submission.

Inside the container: no network, a read-only filesystem except `/tmp` (512 MB tmpfs,
the working directory, and `HOME`), user 65534, the submission and `request.json` under
`/input`, no `/dataset`. Solver output on file descriptor 1 is redirected to stderr. The
image's entrypoint is the runner (`python /opt/runner/run.py`); for an ad hoc run override
it, e.g. `docker run --rm --network none --entrypoint sh dcp-eval/paramita_python:v1 -c
'...'`.

## Traps

- Every Bool an output uses must appear in the formula. The runner reads a Bool the
  formula never mentions as `false`. Constrain it, or leave it out of `outputs`.
- A satisfaction problem must not add soft clauses: a `WcnfFormula` with soft clauses is
  an optimisation, and only its optima are reported.
- A `dict` inside an output comes out as a JSON object (`invalid_output`): return lists.
- An integer output over Bools that many assignments map to one value costs a re-solve per
  assignment during enumeration, since the runner blocks the combination of Bools, not the
  value.

## Skeleton

The frame of an optimisation submission; the model goes where the comment says. A
satisfaction model returns `(formula, pool), outputs` with a `CnfFormula`
(`add_to_container(constraints, to_cnf, formula, pool)`). A complete
submission is the pilot fixture [tests/fixtures/model_paramita.py](../../../tests/fixtures/model_paramita.py).

```python
from paramita.containers import WcnfFormula
from paramita.modelling import Bool, DimacsVariablePool, add_to_weighted_container, to_cnf


def create_model(instance):
    """<What the problem is.>"""
    n = instance["n"]  # <what the field holds>
    x = [Bool(f"x_{i}") for i in range(n)]  # <the declared output>
    # ... the model: constraints (a Boolean expression) and the expression to maximise
    formula, pool = WcnfFormula(), DimacsVariablePool()
    add_to_weighted_container(to_maximise, constraints, to_cnf, formula, pool)
    return (formula, pool), {"x": x}, objective
```

## Standalone run

The header (the first lines of the file) and the run block (the last):

```python
# <problem>: a Paramita (Python) model from DCP Rosetta.
# Download the `<problem>.json` instances from the model's page:
#   https://dcp-bench.github.io/DCP-Rosetta/problems/<problem>.html
# Then install Paramita with its EvalMaxSAT solver (the build needs Linux, git, cmake,
# a C++ compiler and zlib) and run the model on the first instance:
#   pip install paramita numpy
#   paramita plugins build cmake '#maxsat-solvers/mse22-EvalMaxSAT2022'
#   python <problem>.py <problem>.json
```

```python
if __name__ == "__main__":
    import json
    import sys
    import numpy as np
    from paramita.modelling import evaluate
    from paramita.solvers import MAXSAT_ANSWER, MaxSatSolver

    instances = json.load(open(sys.argv[1]))
    index = 0 if len(sys.argv) <= 2 else int(sys.argv[2])

    (formula, pool), outputs, objective = create_model(instances[index])

    solver = MaxSatSolver.from_name("EvalMaxSAT2022")
    # copy the formula into the solver: the hard clauses, then each soft clause with its weight
    solver.add_clauses(formula.hard_clauses())
    for weight, clause in formula.soft_clauses():
        solver.add_clause(clause, weight)

    if solver.solve() == MAXSAT_ANSWER.OPTIMAL:
        # the value of every variable by name: a literal is true when it is positive
        truth = {pool.decode_literal(abs(lit)).name: lit > 0 for lit in solver.model()}
        value = np.vectorize(lambda e: evaluate(e, truth))  # make it work on nested variables
        for name, output in outputs.items():
            print(name, "=", value(output))
        print("objective =", evaluate(objective, truth))
    else:
        print("No solution")
```

Every model carries this header and run block (for a satisfaction model the run block
uses `SatSolver.from_name("Cadical300")`, `solver.add_clauses(formula.clauses())` and
`if solver.solve():`, and the header builds `'#sat-solvers/cadical-3.0.0'` instead), with `<problem>` replaced by the
problem id: the header as the first lines, the run block as the last, the model between
them. The runner loads the file as module `candidate`, so the block never runs during
evaluation. For a problem whose instance file is `[]`, the header drops the download line
and the file argument (`python <problem>.py`), and the run block calls `create_model({})`
without reading a file.

## Seed

The request may carry an optional integer `seed` (see [evaluation/README.md](../../../evaluation/README.md)). Honoured for satisfaction (CaDiCaL 3.0.0, `solver.set("seed", seed)`), including every re-solve of an enumeration. Not honoured for optimisation: EvalMaxSAT 2022 has no seed (its parameter space is empty) and the runner ignores the request's seed for it. Without a seed CaDiCaL keeps its default.
