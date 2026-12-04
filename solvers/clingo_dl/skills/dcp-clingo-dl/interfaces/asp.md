# clingo-dl in Python (clingo-dl package)

The Python API of clingo-dl: the module `clingodl` provides `ClingoDLTheory`, which is registered with a `clingo.Control`; clingo holds the program, grounds it and solves it, and the theory holds the integer assignment. What holds in every interface (the language, difference constraints, outcomes, objectives, enumeration) is in [SKILL.md](../SKILL.md).

## Install

```bash
pip install clingo-dl
python3 -c "import clingo, clingodl; print(clingo.__version__, clingodl.ClingoDLTheory().version())"
```

Tested with clingo-dl 1.5.1 and clingo 5.8.3 on Python 3.12. The wheels are CFFI modules with no licence key or account. The package installs `python -m clingodl` (also `pyclingodl`), clingo-dl's command line without variable minimisation: `python -m clingodl 0 model.lp` prints each model, then `Assignment:` with its values. Details: [clingo-dl README](https://github.com/potassco/clingo-dl) and the [INSTALL guide](https://github.com/potassco/clingo-dl/blob/master/INSTALL.md).

## Quick start

```python
from clingo import Control
from clingo.ast import ProgramBuilder, parse_string
from clingodl import ClingoDLTheory

program = """
&diff { 0 - x } <= 0. &diff { x - 0 } <= 4.      % 0 <= x <= 4
&diff { y - x } >= 2.                            % y is at least 2 after x
&diff { y - 0 } <= 4.
"""

thy = ClingoDLTheory()
ctl = Control(["1"])
thy.register(ctl)                                     # 1. before the program is added
with ProgramBuilder(ctl) as builder:                  # 2. add through the theory's rewriting
    parse_string(program, lambda stm: thy.rewrite_ast(stm, builder.add))
ctl.ground([("base", [])])                            # 3. ground
thy.prepare(ctl)                                      # 4. between ground and solve
with ctl.solve(yield_=True, on_model=thy.on_model) as handle:   # 5. solve, telling the theory about each model
    for model in handle:
        print({str(symbol): value for symbol, value in thy.assignment(model.thread_id)})
    print("satisfiable:", handle.get().satisfiable)
```

Output: an assignment such as `{'x': 0, 'y': 2}`, then `satisfiable: True`.

## Modelling

API reference: [clingo.theory.Theory](https://docs.potassco.org/clingo/python-api/current/clingo/theory.html) (the base of `ClingoDLTheory`) and the [`ProgramBuilder`](https://docs.potassco.org/clingo/python-api/current/clingo/ast.html)

| Need | API |
|---|---|
| theory object | `ClingoDLTheory()`; `thy.version()` gives `(1, 5, 1)` |
| options, before `register` | `thy.configure("propagate", "full")`; keys `propagate`, `propagate-root`, `propagate-budget`, `add-mutexes`, `sort-edges`, `dl-heuristic`, `shift-constraints`, `compute-components`, `rdl`; a bad key or value raises `RuntimeError` |
| register with a control | `thy.register(ctl)` |
| add a program | `ProgramBuilder(ctl)` with `parse_string(text, lambda stm: thy.rewrite_ast(stm, builder.add))` |
| ground | `ctl.ground([("base", [])])`, then `thy.prepare(ctl)` |
| solve | `ctl.solve(yield_=True, on_model=thy.on_model)` |
| read all values of a model | `thy.assignment(model.thread_id)`: pairs of the variable (a `clingo.Symbol`) and an `int` |
| read one value | `i = thy.lookup_symbol(clingo.Function("makespan"))` (`None` if unknown), then `thy.get_value(model.thread_id, i)`; `thy.has_value(model.thread_id, i)` |
| ASP constants of the data | facts in the program text, or `clingo.Control(["-c", "n=5"])` |

- **`ctl.add("base", [], "&diff { x } >= 1.")` does not work**: the theory atom is not rewritten, and grounding fails with `no definition found for theory atom`. Add a program that contains `&diff` through the builder. (A program with no `&diff` can use `ctl.add` and no theory at all.)
- Variables are symbols: `start(3)` is `clingo.Function("start", [clingo.Number(3)])`, printed `start(3)`; a tuple term prints `(a,1)`. Read a symbol back with `symbol.number`, `symbol.string`, `symbol.name`, `symbol.arguments` and `str(symbol)` (a shown atom's argument: `atom.arguments[0].string` for a string, `.number` for an integer).
- **Order matters in one text.** A `#program name(v,b).` line starts a part that runs to the next `#program` line or the end of the text, so put facts and the base program first and the parts you ground later last. Facts written after a part belong to that part and never reach `base`.
- Time limit: run the solve asynchronously, as in the clingo documentation: `ctl.solve(async_=True, yield_=True, on_model=thy.on_model)`, `handle.wait(seconds)`, `handle.cancel()`.

## Solving

| Want | Setting |
|---|---|
| one model (default) | `Control(["1"])` or `ctl.configuration.solve.models = 1` |
| every model | `Control(["0"])` |
| one model per shown answer | `ctl.configuration.solve.project = "show"` |
| optimisation with proof | `ctl.configuration.solve.opt_mode = "optN"` |
| threads, seed | `Control(["-t", "4"])`, `Control(["--seed=7"])` |

Solve result, `handle.get()` after the loop ([`SolveResult`](https://docs.potassco.org/clingo/python-api/current/clingo/solving.html)): `satisfiable`, `unsatisfiable` (proven), `exhausted` (the search finished), `interrupted`, `unknown`. With one model requested, `exhausted` is false after a satisfiable run even though the model is complete; read `satisfiable`.

Errors: a syntax error or an unsafe rule raises `RuntimeError` (`syntax error`, `grounding stopped because of errors`); the detailed message, with the line and column inside the program text, goes to stderr, and `Control(["1"], logger=callback)` hands each message `(code, text)` to the callback. A `&diff` that is not a difference constraint is accepted while the program is added, grounded and prepared, and raises `RuntimeError: normalizing difference constraint failed: ...` when the first solve starts.

Reading values: a model's shown atoms are `model.symbols(shown=True)`; the integer assignment is the theory's (`thy.assignment`), not the model's atoms. Read it inside the loop over the models, while the model is current.

## Optimising a variable

`ClingoDLTheory` has no optimiser. Add a part that bounds the variable, ground it once per improvement, and solve again until no model exists; the last value read is the optimum.

```python
PROGRAM += """
#program upper(v,b).
&diff { v - 0 } <= b.        % for maximising use: &diff { 0 - v } <= -b.  (a lower bound)
"""
# ... register, add (facts and base program first), ground the base part ...
objective = clingo.Function("makespan")
best = None
while True:
    thy.prepare(ctl)
    found = None
    with ctl.solve(yield_=True, on_model=thy.on_model) as handle:
        for model in handle:
            found = thy.get_value(model.thread_id, thy.lookup_symbol(objective))
        handle.get()
    if found is None:
        break                                     # nothing strictly better: best is the optimum
    best = found
    ctl.ground([("upper", [objective, clingo.Number(best - 1)])])   # strictly better: maximising uses best + 1
```

- With one model per call the loop ends in `UNSAT`, and `best` is proven optimal. An interrupted solve (`handle.cancel()` after a deadline) leaves `best` as only the best found.
- The objective variable must occur in a constraint, or `lookup_symbol` returns `None`.
- Grounded bounds cannot be removed. To keep the problem open afterwards (to list the optimal solutions), declare the bound as an external: `#external bound(kind,v,b).` and `&diff { v - 0 } <= b :- bound(upper,v,b).`, ground the part once, and switch it on or off with `ctl.assign_external(clingo.Function("bound", [...]), True)`. The [all-optimal example](../assets/asp/all-optimal/README.md) pins the optimum this way.
- An objective on **atoms** needs no loop: `#minimize` with `opt_mode = "optN"`, see the [late-jobs example](../assets/asp/late-jobs/README.md).
- Worked examples: [minimise](../assets/asp/minimise/README.md), [maximise](../assets/asp/maximise/README.md), [scheduling](../assets/asp/scheduling/README.md).

## All solutions

Set `models = 0`: one model per answer set, each with the assignment `thy.assignment` gives for it ([all-solutions](../assets/asp/all-solutions/README.md)). The same atoms with other numbers are one model. To list the numeric solutions too, solve with one model, record it, add an integrity constraint over its values and solve again; adding rules means adding through the builder and grounding the new part:

```python
part = f"block{count}"
with ProgramBuilder(ctl) as builder:
    parse_string(f"#program {part}.\n:- &diff {{ x - 0 }} = {vx}, &diff {{ y - 0 }} = {vy}.",
                 lambda stm: thy.rewrite_ast(stm, builder.add))
ctl.ground([(part, [])])
```

See [all-assignments](../assets/asp/all-assignments/README.md); each solution costs one more solve, and a loosely bounded variable has many values, so cap the count. All **optimal** solutions: prove the optimum, pin it with externals, then enumerate ([all-optimal](../assets/asp/all-optimal/README.md)); with an atom objective, `opt_mode = "optN"` and `models = 0` yield the optimal models (keep those with `model.optimality_proven`).

## Common issues

| Problem | Likely cause | Fix |
|---|---|---|
| `RuntimeError: grounding stopped because of errors` with `no definition found for theory atom` | `ctl.add` of text with `&diff`, or `register` not called before the program | `thy.register(ctl)` first; add through `ProgramBuilder` and `rewrite_ast` |
| `RuntimeError: invalid value for 'propagate'` | A wrong option value or key in `thy.configure` | Use the option's documented values (`no`, `inverse`, `partial`, `partial+`, `zero`, `full`) |
| `thy.assignment` is empty | The program has no constraint over a variable, or the facts landed in a `#program` part | Constrain the variables; put the base program before any `#program` line |
| `lookup_symbol` returns `None` | The variable is not in any constraint, or is written differently (`start(3)` against `start(03)`, a string) | Build the symbol with the same term as the constraint |
| Optimisation loop does not stop | The objective is unbounded in the improving direction | Bound it in the program (`&diff { 0 - makespan } <= 0`) |
| A bound cannot be removed after the loop | It was grounded as a plain constraint | Use `#external` and `assign_external` |
| `python support not available` | `#script(python)` in a program | Not supported in the pip wheel; express the logic in rules |
| Interpreter exits with code 139 | Reading a configuration value from a temporary `Control` | Keep the `Control` in a variable first |

## Runnable examples

Each folder under `assets/` is a standalone program with its README.

| Example | Pattern |
|---|---|
| [satisfy](../assets/asp/satisfy/README.md) | one model: a schedule with release times and a deadline |
| [all-solutions](../assets/asp/all-solutions/README.md) | every model (answer set) with its assignment |
| [all-assignments](../assets/asp/all-assignments/README.md) | every numeric solution, with a nogood over the values |
| [minimise](../assets/asp/minimise/README.md) | minimise a variable with the bound loop |
| [maximise](../assets/asp/maximise/README.md) | maximise a variable |
| [all-optimal](../assets/asp/all-optimal/README.md) | prove the optimum, pin it with externals, list every optimal order |
| [infeasible](../assets/asp/infeasible/README.md) | no model: `unsatisfiable` |
| [scheduling](../assets/asp/scheduling/README.md) | job shop from a JSON file |
| [late-jobs](../assets/asp/late-jobs/README.md) | reified constraints and `#minimize` over atoms |
| [plain-clingo](../assets/asp/plain-clingo/README.md) | no `&diff`: a plain control, `#minimize` with `optN`, a constant with `-c` |
