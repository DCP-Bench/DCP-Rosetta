# clingo_dl_cpp: how this integration realises the submission contract

Read [the submission contract](../../CONTRACT.md) first; this file only says how clingo-dl in
C++ expresses it. Runner: [run.py](run.py), which calls `main("cpp")` in
[runner/runtime.py](../../../runner/runtime.py) (`cpp_solver`). That compiles the submission
together with the driver [cpp/driver.cpp](cpp/driver.cpp) and the header
[cpp/dcp.h](cpp/dcp.h) (the `dcp::Model` base class) using
[cpp/CMakeLists.txt](cpp/CMakeLists.txt), then runs the binary, which owns `main`, the clingo
control and clingo-dl theory, grounding, solving, optimising, enumeration and printing. The solver
skill ([../skills/dcp-clingo-dl/SKILL.md](../skills/dcp-clingo-dl/SKILL.md), its `cpp` interface)
covers the clingo-dl C API and clingo's C++ API with standalone programs (own `main`);
[Example](#example) below shows how one becomes a submission. The submission is the ASP program
(`&diff` constraints included) as text inside C++, so what the Python integration
[clingo_dl_asp](../asp/CONTRACT.md) says about the language still holds.

## Submission file

One C++17 source file, `model.cpp`, compiled as a second translation unit next to
`driver.cpp`. It starts with `#include "dcp.h"`, which includes `<clingo.hh>`, `<clingo-dl.h>`,
`<nlohmann/json.hpp>`, `<cstddef>`, `<functional>`, `<map>`, `<memory>`, `<stdexcept>`,
`<string>`, `<utility>`, `<vector>` and declares `using nlohmann::json;` (not `using namespace
Clingo`: write `Clingo::`). Include anything else yourself. The file defines **one class derived
from `dcp::Model`** and ends with **`DCP_MODEL(ClassName)`**; it has **no `main`**, creates no
`Clingo::Control` and no theory, and runs no search itself.

## Entrypoint

`DCP_MODEL(M)` defines the function the driver calls:

```cpp
std::unique_ptr<dcp::Model> dcp_make(const json& instance);   // DCP_MODEL(M): return std::make_unique<M>(instance);
```

so the class needs a constructor `explicit M(const json& instance)`, which calls these member
functions of `dcp::Model`:

| Call | Effect |
|---|---|
| `program(text)` | add ASP text: facts, rules, `&diff` constraints, `#show`, `#minimize` |
| `output(name)` | declare an output, read from the shown atoms or the variables (see [Outputs](#outputs)) |
| `output(name, reader)` | declare an output whose JSON value the model's own function computes |
| `minimize_variable(v)`, `maximize_variable(v)` | the objective is a difference-logic variable |
| `minimize_cost()`, `maximize_cost()` | the objective is the cost of the program's `#minimize` / `#maximize` |

The constructor builds the whole model; the driver constructs it once. An exception from it (a
missing field: `instance.at` throws; a second objective) is status `error` with the message as
detail. No `#theory` block and no `#program` line are needed (the driver appends its own parts
`bound_ub`, `bound_lb` and `block<k>`: do not use those names).

## Instance

`instance` is the request's `instance` object as an `nlohmann::json`, 0-based. Nothing is
converted into facts for you: write them into the program text from the data, e.g.
`facts += "dur(" + std::to_string(j) + "," + std::to_string(d[j]) + "). ";`. Take every size from
`instance` (`instance.at("n").get<int>()`, `std::vector<int> w = instance.at("w")`, ragged and
mixed-type rows are ordinary JSON). Mind the program's integers: clingo reads an integer literal
beyond 32 bits as a wrapped value without a word, so the driver refuses a literal of ten or more
digits that does not fit (`error`, "does not fit in 32 bits"); values you compute and write as
text are covered once they are in the program text, values added up inside the solver are not.

## Outputs

Declare each output the brief names, once, with the name the brief gives, and no others (an
extra name is `invalid_output`; declare each name once).

- **`output(name)`** rebuilds a nested list from the model's atoms. The program has either
  shown atoms `name(i, ..., value)` (value last; an integer, or `true` / `false`) or difference
  logic variables `name(i, ...)` (an integer value in the assignment). The predicate or variable
  name is the output name with its first character after any leading underscores lowered
  (`N` -> `n`, `_A` -> `_a`), because an ASP atom cannot start with a capital. Indices are
  integers, **0-based and contiguous** at every level. Both carriers for one output, neither, a
  scalar with several values, an index gap, an unindexed atom (`x.`), and two arities under one
  name are an `error`. A variable only has a value if some constraint that took part in the model
  mentions it. Atoms not read by any output are ignored.
- **`output(name, reader)`**, with `reader` a `std::function<json(const dcp::Solution&)>`,
  returns the JSON value itself. `Solution` offers `atoms(pred)` (the shown atoms of a
  predicate), `variables(name)` (the variables of that name with their values), `value(variable)`
  (one variable, a term such as `"makespan"` or `"start(3)"`, throws when it has no value) and
  `nested(pred, key)` (what `output(name)` does). A 64-bit number is fine here, since the JSON is
  yours.
- **What a reader looks at is the solution's identity.** Every atom or variable read through
  `Solution` becomes part of the nogood that rules this solution out when more are asked for.
  Read everything that distinguishes two solutions through `Solution`, and nothing else.

## Objective

A satisfaction problem declares none. An optimisation problem calls **one** of:

- `minimize_variable("v")` / `maximize_variable("v")`: `v` is a term naming a variable that
  occurs in a `&diff` constraint (`"makespan"`, `"cost(0)"`). Its value in the assignment is the
  objective, reported as is, so it must be the problem's own value; an offset to a variable is
  `&diff { z - y } = 3.` with `z` as the objective, a sum of variables is not expressible.
- `minimize_cost()` / `maximize_cost()`: the program has `#minimize { ... }.` (or weak
  constraints) or `#maximize { ... }.` at **one priority level**, and the call states which, so the
  driver can report the problem's own value (clingo stores a `#maximize` cost negated; the
  driver negates it back). A constant is an element of its own (`3,offset`). The call and the
  statements must agree; several levels, or none, end as `error`.

Both at once, or two calls, is an `error`. Never bound the objective yourself: the driver does.

## Solving

- The driver creates a `Clingo::Control` with the argument `0` (all models), creates the
  clingo-dl theory with its defaults (propagation `no`, integers only), registers it, adds the
  model's program text and its own bound parts through the theory's rewriting, grounds the base
  part once and solves repeatedly with an asynchronous solve it can cancel at the deadline.
- **Optimising a variable**: solve for any model, then require the variable to be strictly
  better (`<= value - 1` for a minimisation, `>= value + 1` for a maximisation) through a
  retractable bound, until the constraints are unsatisfiable (clingo-dl has no optimiser of its
  own). Each model is an `incumbent` record (`seconds` from after the model was built). The last
  value is the optimum, which is then pinned (`variable = optimum`) for enumeration.
- **Optimising a cost**: one solve in clingo's default optimisation mode; each strictly better
  model is an `incumbent`; when the search ends the last model is the proven optimum and the
  cost is pinned (`opt_mode = enum,<cost>`) for enumeration.
- **Nothing is emitted before the proof**: a timeout before the optimum is proven is `timeout`
  with no solution. With `solution_limit == 1` the optimum is printed with status `limit`.
- **More than one solution**: after each reported solution the driver adds a nogood over what
  its outputs read (the shown atoms, and `&diff { v - 0 } = value` for variables) and solves
  again, until the limit or until there is none, so each further solution is a new solve.
  Solutions equal in their declared outputs are reported once. A variable output with slack gives a
  solution per value, so ask for few solutions then.
- **Statuses**: `solution` records then one `status`: `limit` (the limit was reached),
  `complete` (the search is exhausted after at least one solution), `unsat` (no model),
  `timeout` (the deadline passed), `error` (any exception, with clingo's own messages first:
  `<string>:3:1-9: error: ...`, line numbers are the program text's, then the exception text).
  A `&diff` that is not a difference constraint is `error` ("only constraints of form &diff
  {u - v} <= b are accepted") when the first solve starts.
- **Time**: the deadline is `max(0.1, execution_timeout - 0.3)` seconds after the binary
  starts, so the constructor, adding and grounding count; the wait for each model is cut at the
  deadline. Grounding cannot be interrupted: a grounding that overruns is killed by the runner at
  `execution_timeout` (status `timeout`). A nonzero exit (a crash) is `error` ("C++ process exited
  N"). The evaluator maps `timeout` to `execution_timeout`, `unsat` to `no_solution` and `error`
  to `execution_error`.

## Compilation

Yes. `cpp_solver` copies the file to `/tmp/model.cpp` and runs `cmake -S /opt/cpp -B /tmp/build
-DCMAKE_BUILD_TYPE=Release` then `cmake --build /tmp/build -j1`. The project
([CMakeLists.txt](cpp/CMakeLists.txt)) builds `driver.cpp` and `/tmp/model.cpp` as C++17 into
`candidate`, include directory `/opt/cpp`, linking `libclingo-dl`, `libclingo`,
`nlohmann_json::nlohmann_json` and `Threads::Threads`. Both steps share one budget,
`compilation_timeout` (default 120 s); a compiler error is `compilation_error` ("C++ compilation
failed; see stderr") with the build log on stderr. Every evaluation run compiles the driver and
the model first (about 5 s). The binary then gets `execution_timeout`.

## Environment

Image `dcp-eval/clingo_dl_cpp:v1` ([Dockerfile](Dockerfile)), on `python:3.12.11-slim-bookworm`:
g++ 12.2 (Debian `g++ 4:12.2.0-3`), make 4.3, CMake 3.25.1, nlohmann/json 3.11.2
(`/usr/include/nlohmann/json.hpp`), and **clingo 5.8.3 with clingo-dl 1.5.1** from conda-forge,
installed from the hashed [conda-lock.txt](conda-lock.txt) with micromamba into `/opt/clingo`
(`/opt/clingo/include`, `/opt/clingo/lib`; the image sets `CMAKE_PREFIX_PATH=/opt/clingo`, and the
project links the libstdc++ beside libclingo first, which is newer than Debian's). Python 3.12.11
for the runner. The CMake project the runner builds is `/opt/cpp` (with `dcp.h` and `driver.cpp`),
the runner is `/opt/runner/run.py` plus `runtime.py`. The conda packages also hold the
`clingo` and `clingo-dl` applications in `/opt/clingo/bin`, which is not on `PATH` and which a
submission cannot run (it is one source file, compiled); the libraries are not on the default
loader path, only in the binary's rpath. No licence, no edition limits.

The evaluator ([evaluation/execution.py](../../../evaluation/execution.py)) runs the container
with no network, a read-only root file system, user 65534, `HOME=/tmp` and working directory
`/tmp` (a 512 MiB writable tmpfs with `exec`), `/input` read-only with only `model.cpp` and
`request.json`, all capabilities dropped, at most 128 processes, and the memory and CPU limits of
the run (default 2048 MB, 1 CPU). For an ad hoc build, override the entrypoint and repeat the
runner's steps:

```sh
docker run --rm --network none -v $PWD/model.cpp:/tmp/model.cpp:ro --entrypoint sh \
  dcp-eval/clingo_dl_cpp:v1 -c 'cmake -S /opt/cpp -B /tmp/b -DCMAKE_BUILD_TYPE=Release \
  && cmake --build /tmp/b && echo "{\"instance\": {\"n\": 2, \"optimize\": true}, \
  \"solution_limit\": 2, \"execution_timeout\": 10}" | /tmp/b/candidate'
```

(the root file system is writable here, which the evaluator's is not; `/tmp/model.cpp` must be
copied if it is mounted read-only elsewhere). The binary reads the request (`instance`,
`solution_limit`, `execution_timeout`) on stdin and prints `solution` and `incumbent` records
then one `status` record on its stdout (the process's own `std::cout` and `printf` go to stderr).

## Traps

- **Printing does not reach the protocol.** The driver writes its records to a private copy of
  stdout and points `std::cout` and `printf` at stderr, so a model's own printing ends up in the
  log only. Values are reported through `output(...)` alone.
- **Differences only.** `&diff { x - y } <= c` has two variables, a constant, and `<=`, `>=`, `<`,
  `>`, `=`, `!=`. A sum, a product, a third variable or a variable bound to a non-constant is an
  `error`. Compare with a constant using the zero node: `&diff { x - 0 } <= 5`.
- **A variable has a value only if constrained**, and nothing keeps an otherwise free variable
  at zero: give every output variable a lower and an upper bound (`&diff { 0 - x } <= 0`,
  `&diff { x - 0 } <= H`); values may be negative.
- **Variables are not atoms.** `&diff` variables are invisible to the ASP rules: no rule can
  compute with a start time, only with a reified constraint
  (`late(J) :- &diff { 0 - start(J) } <= -D, due(J,D).`).
- **Integers are 32-bit and wrap silently** (see [Instance](#instance)); differences are `int` too.
- **No `#script`**: this build has no Python or Lua scripting.
- **The output name must be unique to one carrier**: `x(1)` shown and the variable `x` both
  existing is an `error` for `output("x")`.
- **A reader that reads less than it returns** makes solutions look the same to the driver:
  two answers differing only in what the reader got elsewhere are not told apart, so the
  enumeration stops early. Read through `Solution`.
- **Enumerating a free variable is slow**: each solution is one more solve call.
- A forgotten `DCP_MODEL(M)` is a link error (`dcp_make` undefined): `compilation_error`.

## Example

The pilot fixture [tests/fixtures/model_clingo_dl.cpp](../../../tests/fixtures/model_clingo_dl.cpp)
(instance fields `n`, `optimize`; outputs `x`, `y`, carried by the difference-logic variables `x`
and `y`; with `optimize` the objective is a clingo `#minimize`):

```cpp
#include "dcp.h"

class Model : public dcp::Model {
 public:
  explicit Model(const json& instance) {
    int n = instance.at("n");
    bool optimize = instance.at("optimize");
    program("n(" + std::to_string(n) + ").");
    program(R"(
val(0..N) :- n(N).
1 { xv(X) : val(X) } 1.
1 { yv(Y) : val(Y) } 1.

% The outputs are difference-logic variables, fixed to the chosen values.
&diff { x - 0 } = X :- xv(X).
&diff { y - 0 } = Y :- yv(Y).
)");
    if (optimize) {
      // The sum is at least n, and minimised.
      program(":- xv(X), yv(Y), n(N), X + Y < N.");
      program("#minimize { X + Y : xv(X), yv(Y) }.");
      minimize_cost();
    } else {
      program(":- xv(X), yv(Y), n(N), X + Y != N.");
    }
    output("x");
    output("y");
  }
};
DCP_MODEL(Model)
```

An objective that is a difference-logic variable (a makespan; three jobs on one machine, the
durations from the instance field `duration`):

```cpp
#include "dcp.h"

class Schedule : public dcp::Model {
 public:
  explicit Schedule(const json& instance) {
    std::vector<int> d = instance.at("duration");
    std::string facts;
    for (size_t j = 0; j < d.size(); ++j) facts += "dur(" + std::to_string(j) + "," + std::to_string(d[j]) + "). ";
    program(facts);
    program(R"(
job(J) :- dur(J,_).
{ before(I,J) } :- job(I), job(J), I < J.
before(J,I) :- job(I), job(J), I < J, not before(I,J).
&diff { start(I) - start(J) } <= -D :- before(I,J), dur(I,D).
&diff { 0 - start(J) } <= 0 :- job(J).
&diff { start(J) - makespan } <= -D :- dur(J,D).
)");
    minimize_variable("makespan");
    output("start");      // the variables start(0), start(1), ...
    output("makespan");
  }
};
DCP_MODEL(Schedule)
```

### From a standalone program to a submission

The skill's examples are standalone programs. To turn one into a submission:

| Standalone program | Submission |
|---|---|
| `#include <clingo.hh>`, `<clingo-dl.h>`, `using namespace Clingo;` | `#include "dcp.h"` (includes them; write `Clingo::`) |
| the program as a string, data inline or read from a file in `main` | `program(text)`, data from `instance` |
| `clingodl_create`, `register`, `ProgramBuilder` with `clingodl_rewrite_ast`, `ground`, `prepare` | none: the driver does it |
| the bound loop on a variable, `#program upper` parts | `minimize_variable("v")` / `maximize_variable("v")` |
| `opt_mode = optN` with `#minimize` | `minimize_cost()` (or `maximize_cost()`) with the statement in the program |
| `solve.models = 0`, the nogood loop | none: the driver enumerates up to `solution_limit` |
| `int main()` printing assignments | none: `output("name")`, or `output("name", reader)` for a custom value |
