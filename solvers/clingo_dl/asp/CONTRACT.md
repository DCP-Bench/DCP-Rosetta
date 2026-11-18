# clingo_dl_asp: how this integration realises the submission contract

Read [the submission contract](../../CONTRACT.md) first; this file only says how clingo-dl
(Answer Set Programming modulo difference constraints) expresses it. Runner: [run.py](run.py),
which turns the instance into facts, grounds them with the submission, solves through the
clingo Python API with the clingo-dl theory registered, and reads the declared outputs from the
shown atoms or from the difference-logic assignment. Everything of clingo's own ASP language
works as in [clingo_asp](../../clingo/asp/CONTRACT.md); this file repeats only what it needs.

## Submission file

One ASP program, `model.lp`, in clingo syntax with `&diff` theory atoms. No other file is
staged, so it cannot `#include` one; `#script` is unavailable (see [Traps](#traps)). The
theory is already declared: do not write a `#theory dl { ... }` block.

## Entrypoint

There is no function. The runner adds the instance facts, then the program text, as the
`base` program, grounds `base` once and solves. Write ordinary rules, constraints,
`&diff { u - v } <= c` atoms, `#show`, and one objective (see [Objective](#objective)). No
`#program` sections are needed (the runner appends its own, named `bound_ub`, `bound_lb`
and `block<k>`; do not use those names).

## Instance

Every JSON field becomes ground facts, **index positions first, value last**, with
0-based indices and one index per list level:

| JSON | Facts |
| --- | --- |
| `"n": 12` | `n(12).` |
| `"demand": [250, 255]` | `demand(0,250). demand(1,255).` |
| `"rules": [[3,1],[2]]` | `rules(0,0,3). rules(0,1,1). rules(1,0,2).` (ragged is fine) |
| `"flag": true` | `flag(true).` (the constants `true` / `false`) |
| `"word": "AB"` | `word("AB").` plus `word_char(0,"A"). word_char(1,"B").` |
| `"words": ["AB","C"]` | `words(0,"AB"). words(1,"C").` plus `words_char(0,0,"A"). words_char(0,1,"B"). words_char(1,0,"C").` |

- **Names**: the first character after any leading underscores is lowered, because a
  capital starts an ASP variable: `N` gives `n/1`, `NUM_CELLS` gives `nUM_CELLS`, `_SHIP`
  gives `_sHIP`. A name with characters other than letters, digits and `_`, or two fields
  that collide after lowering, is refused (`error`).
- **Strings** arrive whole as quoted string terms and, in addition, one `<pred>_char`
  fact per character: the string's list indices, then the 0-based character position,
  then the one-character string. An empty string gives no `_char` facts.
- **Empty lists give no facts at all**, so the predicate may be absent.
- Only integers, Booleans and strings are accepted as leaves; a float, `null` or nested
  object is refused (`error`). An integer beyond 32 bits is refused too (see [Traps](#traps)).
- Extra fields such as `name` and `note` also arrive (`name/1`, `name_char/2`, ...), so do
  not reuse those predicate names for your own rules.
- Instance values appear in `&diff` constants like any other term: `&diff { s(T) - 0 } <= H :- horizon(H).`

## Outputs

A declared output is carried by shown atoms **or** by difference-logic variables, whichever
the program has for it. Its name is lowered like instance fields (output `A` is `a`, `_A` is
`_a`), and the shape is rebuilt from the indices, which must be integers, **0-based and
contiguous** at every level.

| Carrier | The program has | Value |
| --- | --- | --- |
| shown atoms | `start(I,V)` shown, one atom per element, value **last** | an integer, or `true` / `false` (a Boolean may also be `0`/`1`) |
| a variable | `&diff` constraints over the term `start(I)`, indices **all** the arguments | its value in the model's assignment (an integer) |

- scalar `makespan` -> `makespan(V)` shown, or the variable `makespan` (no arguments);
- list `start` -> `start(I,V)` shown, or the variables `start(0)`, `start(1)`, ...;
- 2-D `grid` -> `grid(I,J,V)`, or the variables `grid(I,J)`.

Both carriers for one output is an `error`, as is neither, a scalar with several values, an
index gap and two arities under one name. A variable carries an output only if it occurs in
some `&diff` constraint with a value (a variable the constraints never mention has none). Other
shown atoms and other variables are ignored; `#show start/2.` is the usual form for shown atoms.

## Objective

A satisfaction problem declares none. An optimisation problem uses **one** of:

- **A clingo objective**: `#minimize { ... }.` or `#maximize { ... }.` (integer weights) at one
  priority level and in one direction (all `#minimize` or weak constraints, or all
  `#maximize`). Its sum is the problem's own objective, constant included (a constant is an
  element of its own, `3,offset`). The runner reports that sum; it tells the direction by
  parsing the program twice (as clingo_asp does), because clingo stores a `#maximize`'s sum as
  the negated cost. Several priority levels, or mixed directions, end as `error`.
- **A difference-logic variable**: the fact `minimize_variable(V).` or `maximize_variable(V).`,
  naming the variable `V` (a term such as `makespan` or `cost(0)`), which must occur in a
  `&diff` constraint. Its value in the assignment is the objective value, reported as is. It may be
  derived by rules that ground to a fact (`minimize_variable(makespan) :- objective(min).`), but
  is read only as a fact. An offset or a sum of variables is not expressible; an offset to a
  variable is: `&diff { z - y } = 3.` makes `z` the objective with 3 added to `y`.

Both at once, or several variables, is an `error`. Never write a bound on the objective: the
runner does it, as described under [Solving](#solving).

## Solving

- The runner creates `clingo.Control(["0"])` (all models), registers the clingo-dl theory with
  its defaults (propagation `no`, integers only), grounds once and solves repeatedly. It runs
  the Python `clingodl` module, which has **no optimisation of its own**; the optimising loop is
  the runner's.
- **Optimising with a clingo objective**: one solve in clingo's default `opt` mode. Each
  strictly better model is an `incumbent` record (`seconds` from right after grounding), in the
  problem's terms. When the search ends exhausted the last model is the proven optimum; a
  timeout before that is `timeout` and nothing is reported.
- **Optimising with a variable**: solve for any model, then require the variable to be strictly
  better (`<= value - 1` for `minimize_variable`, `>= value + 1` for `maximize_variable`) through a
  retractable bound, until the constraints are unsatisfiable. Each model is an `incumbent`. The
  last value is the optimum, which is then pinned (`variable = optimum`) for enumeration.
- **More than one solution**: after each reported solution the runner adds a nogood made of
  that solution's declared outputs (the atoms of the shown output predicates, and for variable
  outputs the equalities `&diff { v - 0 } = value`) and solves again, until the limit or until the
  problem has no further solution. A model that differs from an earlier one only in other
  atoms or variables is not a new solution. Solutions that differ in a variable output are
  distinct, so a variable with slack gives a solution per value: enumeration over `start(I)`
  runs through all its values, which `solution_limit` bounds. With a clingo objective the cost is pinned to the
  optimum through `--opt-mode=enum,<cost>`.
- `complete` is reported when the search is exhausted: nothing more to enumerate after at least
  one solution. `unsat` is no model at all; a clingo objective that finds models but ends
  unproven by the deadline is `timeout`.
- The time budget is `execution_timeout`, counted from before grounding and checked while
  waiting for each model: an expired wait cancels the search and reports `timeout`. A grounding
  that overruns is caught by a backstop timer at `execution_timeout` + 5 s, also `timeout`.
- An error is `error` with clingo's own messages first (`<string>:3:1-9: error: ...`, line
  numbers are the program's) and the exception text after.

## Compilation

No separate step. Grounding runs inside the execution budget (`execution_timeout`, with
a 5 s backstop timer); `compilation_timeout` does not apply.

## Environment

Image `dcp-eval/clingo_dl_asp:v1`: clingo 5.8.3 and clingo-dl 1.5.1 (pip wheels, the
`clingodl` module) on Python 3.12.11. Pure ASP only; the image installs nothing else (no JSON
or other library is reachable from ASP, and the runner does all JSON reading and writing).
There is no `clingo` or `clingo-dl` binary on `PATH`: `python -m clingo model.lp` is clingo's
command line and `python -m clingodl model.lp` (or `pyclingodl`) clingo-dl's, which prints each model with
its `Assignment:` and has no variable minimisation. For an ad hoc run, override the entrypoint:
`docker run --rm --network none --entrypoint sh dcp-eval/clingo_dl_asp:v1 -c 'python -m clingodl 0 /m/model.lp'`
(mount the file at `/m`). The evaluator runs the container with no network, a read-only root file
system, user 65534, `HOME=/tmp`, a 512 MiB writable `/tmp` and `/input` read-only.

## Traps

- **Integers are 32-bit and wrap silently.** clingo reads `30000000002` as `-64771070` with no
  warning. The runner refuses an instance integer or a program literal of ten or more digits
  that does not fit (`error`, "does not fit in 32 bits"); a computed value that overflows is
  not caught. Differences are `int` too; keep horizons well inside the range.
- **Only differences.** `&diff { x - y } <= c` has two variables, a constant, and `<=`, `>=`,
  `<`, `>`, `=`, `!=`. A sum (`x + y <= 3`), a product, a third variable or a variable
  bound to a non-constant is `error` ("only constraints of form &diff {u - v} <= b are
  accepted"). Compare with a constant using the zero node: `&diff { x - 0 } <= 5`.
- **A variable has a value only if constrained.** The assignment holds the variables of
  constraints that took part; an unconstrained output variable is an `error`. Give each output
  a lower and an upper bound (`&diff { 0 - x } <= 0`, `&diff { x - 0 } <= H`): nothing keeps
  an otherwise free variable at zero, and values may be negative.
- **Variables are not atoms.** `&diff` variables are invisible to the ASP rules: no rule can
  compute with a start time, only with a reified constraint
  (`late(J) :- &diff { 0 - start(J) } <= -D, due(J,D).`), which is a theory atom in a body.
- **The output name must be unique to one carrier.** `x(1)` shown and the variable `x`
  both exist is an `error`; name the shown atoms and the variables differently if only one is
  declared.
- **No `#script`**: this wheel has no Python or Lua scripting, and `#script (python)` raises
  "python support not available".
- **A scalar output shown twice** (`x(1). x(2).`), **index gaps**, **two arities under one
  output name** and **an unindexed shown atom** (`x.`) are an `error`.
- **Strings with a tab or a non-ASCII character** cannot be loaded: the runner escapes
  strings with JSON rules (`\t`, `\uXXXX`), which clingo does not accept.
- **Enumerating a free variable is slow**: each solution is one more solve call, so ask for
  few solutions when the outputs have slack.

## Example

The pilot fixture [tests/fixtures/model_clingo_dl.lp](../../../tests/fixtures/model_clingo_dl.lp)
(instance fields `n`, `optimize`, arriving as `n/1` and `optimize/1`; outputs `x`, `y`, carried by the
difference-logic variables `x` and `y`; with `optimize` the objective is a clingo `#minimize`):

```prolog
val(0..N) :- n(N).
1 { xv(X) : val(X) } 1.
1 { yv(Y) : val(Y) } 1.

% The tiny reference is an equality when not optimizing and a lower bound when it is.
:- xv(X), yv(Y), n(N), optimize(false), X + Y != N.
:- xv(X), yv(Y), n(N), optimize(true), X + Y < N.

% The outputs are difference-logic variables, fixed to the chosen values.
&diff { x - 0 } = X :- xv(X).
&diff { y - 0 } = Y :- yv(Y).

#minimize { X + Y : xv(X), yv(Y), optimize(true) }.
```

An objective that is a difference-logic variable (a makespan, three jobs on one machine, `dur/2`
and `n/1` from the instance):

```prolog
job(0..N-1) :- n(N).
{ before(I,J) } :- job(I), job(J), I < J.
before(J,I) :- job(I), job(J), I < J, not before(I,J).
&diff { start(I) - start(J) } <= -D :- before(I,J), duration(I,D).
&diff { 0 - start(J) } <= 0 :- job(J).
&diff { start(J) - makespan } <= -D :- duration(J,D).
minimize_variable(makespan).
```
