---
name: dcp-clingo-dl
description: clingo-dl, answer set programming (ASP) extended with difference constraints (`&diff { x - y } <= 3`), from clingo and a theory propagator. Writes ASP programs whose integer variables are bounded by differences, the usual form of scheduling, timetabling and sequencing problems; used from Python (the clingo and clingo-dl packages) or from C++ (libclingo-dl with clingo.hh). Use when writing, debugging or explaining such programs, or when the user has chosen clingo-dl.
license: Apache-2.0
compatibility: "Python: Python 3.10+ and the clingo-dl package (pulls in clingo). C++: a C++17 compiler and the conda-forge clingo-dl package, or clingo-dl built from source against clingo. Tested with clingo-dl 1.5.1 and clingo 5.8.3, both MIT licence; no licence key. The C++ scheduling example also needs the header-only nlohmann/json library."
metadata:
  domain: constraint-programming
  solver: clingo-dl
  paradigm: asp
  interfaces: "asp, cpp"
---

# clingo-dl

clingo-dl is clingo (an ASP system: a logic program is grounded, then searched for stable models) with a theory propagator for difference logic. Besides atoms, a program has **integer variables** that appear only in constraints of the form `x - y <= c`. The rules choose the discrete structure (which task goes first), the propagator keeps the numbers consistent (start times), and the answer set comes with one integer assignment. The modeller's main idea: ASP decides, difference constraints time it; a variable is never an ASP term, so no rule can compute with its value.

## Pick an interface

Read this file and the interface below.

| | ASP (Python API) | C++ (C API of clingo-dl, clingo's C++ API) |
|---|---|---|
| Read | [interfaces/asp.md](interfaces/asp.md) | [interfaces/cpp.md](interfaces/cpp.md) |
| Package | `clingo-dl` wheel (module `clingodl`) with `clingo`, used from Python | conda-forge `clingo-dl` (libraries, `clingo.hh`, `clingo-dl.h`), or built from source |
| Theory calls | the `ClingoDLTheory` class | the `clingodl_*` functions of `clingo-dl.h` |
| Optimise a variable | no built-in call: the model's loop tightens a bound (shown in the interface file) | the same: no call in the library, the loop is the model's |

The `clingo-dl` command-line application, which does minimise a variable, is not covered. The conda package contains it; the pip package has no such binary, only the command line `python -m clingodl` (also `pyclingodl`).

## Contents
- [Modelling](#modelling)
- [Difference constraints](#difference-constraints)
- [Solving](#solving)
- [Optimisation](#optimisation)
- [All solutions](#all-solutions)
- [Common issues](#common-issues)
- [Further reading](#further-reading)
- Per interface: [ASP](interfaces/asp.md), [C++](interfaces/cpp.md); sources in [sources.md](sources.md)

## Modelling

The rule language is clingo's: [language reference](https://potassco.org/guide/language/). The parts a first program needs:

| Need | Syntax |
|---|---|
| fact, rule, integrity constraint | `p(1).`, `q(X) :- p(X).`, `:- p(X), q(X).` |
| choice with bounds | `1 { first(X,Y); first(Y,X) } 1 :- task(X), task(Y), X < Y.` |
| negation as failure | `not first(X,Y)` |
| integer range | `task(1..N).` |
| count / sum / min / max | `#count { T : late(T) }`, `#sum { W,T : cost(T,W) }`, `#max`, `#min` |
| minimise / maximise atoms | `#minimize { 1,T : late(T) }.`, `#maximize { ... }.` |
| output | `#show first/2.` |

- Names starting with a capital are **variables**; predicates and constants are lowercase. `X`, `T` stand for values: in `&diff { start(T) - 0 } <= H` the variable `T` is replaced by each task when the program is grounded.
- Every variable must occur in a positive body literal, or the program is unsafe.
- Aggregate elements are **sets of tuples**: `#sum { D : dur(T,D) }` counts a duration shared by two tasks once. Add the index: `#sum { D,T : dur(T,D) }`. This holds for `#minimize` weights too.
- An aggregate cannot be compared with another aggregate, and cannot sit inside arithmetic (`N + #sum { ... }` is a syntax error): bind it to a variable first.
- Integers are 32-bit and **wrap silently**: `30000000002` reads as `-64771070`. Keep numbers small.
- With no `#show` every atom is shown; once one appears only the listed signatures are.
- Aggregate elements may hold arithmetic and negative weights: `:- #sum { W*D,L : coef(L,W), val(L,D) } != 0.` is a constraint on a sum. Use `|X-Y|` for absolute values and `==` or `=` to compare terms.
- Strings are constants in double quotes (`letter("S")`); the interface file shows how to read a symbol's string, number or printed text back.
- A program without `&diff` needs no theory: plain clingo (a control, `add`, `ground`, `solve`).

## Difference constraints

A theory atom `&diff { u - v } <= c` says that the integer variable `u` exceeds `v` by at most `c`.

| Part | Rule |
|---|---|
| variables `u`, `v` | any ground term (`start(3)`, `makespan`, `(job,2)`), **not** an ASP variable's value; integers |
| `0` | the zero node: `&diff { x - 0 } <= 5` is `x <= 5`, `&diff { 0 - x } <= -2` is `x >= 2`. `&diff { x } <= 5` is the same as `x - 0` |
| comparison | `<=`, `>=`, `<`, `>`, `=`, `!=` |
| constant `c` | an integer term, arithmetic allowed (`H - D`, `-D*2+1`); ASP variables in it must be bound in the body |
| anything else | `x + y <= 3`, a product, a coefficient (`2*x - y`) or a third variable: an error ("only constraints of form &diff {u - v} <= b are accepted"), raised when the first solve starts; `x - x <= c` is accepted (it is `0 <= c`), and `1.5` is a syntax error |

```prolog
&diff { start(T) - 0 } <= H - D :- task(T,D), deadline(H).   % T ends by the deadline
&diff { start(X) - start(Y) } <= -D :- first(X,Y), task(X,D).% X ends before Y starts
```

- **In a rule head** the constraint must hold whenever the body does. **In a rule body** it is a literal like any atom: it is true exactly when the constraint holds, and its negation is enforced otherwise (`late(J) :- &diff { start(J) - 0 } > Due - D, job(J,D,Due).` derives `late(J)` exactly when the job ends late). That is the way to count or penalise a numeric condition.
- **The assignment** is one integer per variable that occurs in some constraint that took part in the model, relative to the zero node. It is not unique: clingo-dl reports one, so answer set enumeration yields one assignment per answer set. Bound every variable you read, below and above (`&diff { 0 - start(T) } <= 0`), because nothing keeps a loosely constrained variable at 0 and values may be negative.
- A variable with no constraint has no value and is absent from the assignment.
- A cycle with negative total weight is unsatisfiable: `x - y <= -1` and `y - x <= -1` together have no model.

## Solving

A run ends in one of three outcomes: a model is found, the search ends with no model (proven unsatisfiable), or it is stopped early. The result attributes, the registration order and the options are in the interface files ([ASP](interfaces/asp.md#solving), [C++](interfaces/cpp.md#solving)). Theory options (`propagate`, `add-mutexes`, `sort-edges`, `dl-heuristic`) trade propagation strength for speed; the default `propagate = no` only detects conflicts. Documented in the [clingo-dl repository](https://github.com/potassco/clingo-dl).

## Optimisation

There are two kinds of objective:

- **Atoms** (`#minimize`, `#maximize`): clingo's own optimisation, ranked by priority level, with `model.cost` per level (the **negated** value for `#maximize`). Without `opt_mode = "optN"` the single model is not proven optimal; with it and one model requested, the last model yielded is. Use this to count or weigh atoms, including reified constraints (`late(J)`).
- **A difference-logic variable** (a makespan, a lateness): the libraries (the Python module and the C API) have **no call to minimise a variable** (the `clingo-dl` application's `--minimize-variable` is not in them). Write the loop yourself: find a model, read the variable, add a bound that is strictly better, solve again until unsatisfiable; the last value is the optimum. Make the bound an external if it must be removed later (to list the optimal solutions). Calls and a worked loop: [ASP](interfaces/asp.md#optimising-a-variable), [C++](interfaces/cpp.md#optimising-a-variable).

Maximise with `#maximize` or the lower-bound loop rather than negating a minimisation. A constant offset on a variable is expressible: `&diff { z - y } = 3.` makes `z` three above `y`. A sum of variables is not.

## All solutions

Enumerate with every model requested. The models are **answer sets**: two answer sets that differ only in the numbers share the same atoms and are one model, with one assignment. To list assignments too, add a nogood over the values you report (the interface files show it). Project onto the shown atoms to drop duplicates from auxiliary atoms (`project = "show"`). All **optimal** solutions: with an atom objective, `opt_mode = "optN"` with every model requested yields the improving models and then the optimal ones, so keep the models whose `optimality_proven` is true. With a variable objective, prove the optimum, pin it with an equality on the variable, and enumerate; the interface files have the sequence.

## Common issues

| Problem | Likely cause | Fix |
|---|---|---|
| `no definition found for theory atom: diff/0` | `ctl.add(...)` of a program with `&diff`, or the theory not registered | Register the theory first and add the program through the program builder with the theory's rewriting (`rewrite_ast`, `clingodl_rewrite_ast`) |
| `normalizing difference constraint failed: only constraints of form &diff {u - v} <= b are accepted` | A sum, a product, a third variable or a non-integer constant in `&diff` | Rewrite with one difference and a constant; use the zero node `0` for bounds |
| Assignment is empty, or a variable is missing | The variable appears in no constraint, or a fact was added after a `#program` line and landed in that part | Constrain it; put facts and the base program before any `#program` part |
| Variable has a huge or negative value | No lower or upper bound on it | Add `&diff { 0 - x } <= 0` and `&diff { x - 0 } <= horizon` |
| `parse error` on `N + #sum { ... }` or `#sum {...} != #sum {...}` | Aggregate inside arithmetic or compared with an aggregate | Bind each aggregate to a variable first |
| Sum or count is smaller than expected | Aggregate elements are sets of tuples | Add a distinguishing term: `#sum { D,T : ... }` |
| Optimum search never ends | The objective variable is unbounded, or the horizon is huge | Bound it; use the sum of durations as the horizon |
| Wrong number | An integer beyond 32 bits | Keep values inside 32-bit |

Problems that depend on one API are in the interface files ([ASP](interfaces/asp.md#common-issues), [C++](interfaces/cpp.md#common-issues)).

## Further reading

- Repository, README, options and changes: [clingo-dl](https://github.com/potassco/clingo-dl)
- clingo's language and APIs: [Potassco guide](https://potassco.org/guide/), [Python API](https://docs.potassco.org/clingo/python-api/current/), [C API](https://potassco.org/clingo/c-api/current/)
- Worked encodings: the `examples/taskassignment` folder of the repository
