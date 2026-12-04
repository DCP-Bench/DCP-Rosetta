# clingo-dl in C++ (libclingo-dl and clingo.hh)

The C and C++ API of clingo-dl: `clingo-dl.h` is a C header whose `clingodl_*` functions create a theory, register it with a `Clingo::Control` (clingo's C++ API, `clingo.hh`), rewrite and prepare the program and read each model's integer assignment. clingo holds the program, grounds and solves; the theory holds the assignment. What holds in every interface (the language, difference constraints, outcomes, objectives, enumeration) is in [SKILL.md](../SKILL.md).

## Install

```bash
conda install -c conda-forge clingo-dl            # libclingo, libclingo-dl, clingo.hh, clingo-dl.h, CMake packages
g++ -std=c++17 -O2 model.cpp -o model -I$CONDA_PREFIX/include -L$CONDA_PREFIX/lib -lclingo-dl -lclingo -Wl,-rpath,$CONDA_PREFIX/lib
```

With CMake: `find_package(Clingo CONFIG REQUIRED)`, `find_package(ClingoDL CONFIG REQUIRED)` (with `CMAKE_PREFIX_PATH` set to the prefix) and link the targets `libclingo-dl libclingo`. Tested with clingo-dl 1.5.1 and clingo 5.8.3 from conda-forge, g++ 12, C++17. clingo-dl can also be built from source against an installed clingo (`cmake -S . -B build -DCMAKE_PREFIX_PATH=<clingo prefix>`, [INSTALL.md](https://github.com/potassco/clingo-dl/blob/master/INSTALL.md); the library builds in seconds). The pip wheels ship the headers but are Python extension modules, not libraries to link. MIT licence, no key or account. The scheduling example reads its data with the header-only [nlohmann/json](https://github.com/nlohmann/json) (`conda install -c conda-forge nlohmann_json`, or your package manager); nothing else is needed. The `clingo-dl` command-line application is also in the conda package; it minimises variables (`--minimize-variable`), the library below does not.

## Quick start

```cpp
#include <clingo-dl.h>
#include <clingo.hh>
#include <iostream>
#include <stdexcept>
using namespace Clingo;

static void check(bool ok) {   // clingodl_* return false and leave the message in clingo's error state
    if (!ok) throw std::runtime_error(clingo_error_message() ? clingo_error_message() : "clingo-dl error");
}

struct Handler : SolveEventHandler {   // tells the theory about each model
    clingodl_theory_t *thy;
    explicit Handler(clingodl_theory_t *t) : thy(t) {}
    bool on_model(Model &model) override { check(clingodl_on_model(thy, model.to_c())); return true; }
};

struct Rewrite {   // hands each parsed statement to the theory, which passes the rewritten ones on to the builder
    clingodl_theory_t *thy;
    AST::ProgramBuilder *builder;
    static bool forward(clingo_ast_t *ast, void *data) {
        try {
            clingo_ast_acquire(ast);                       // the reference we are handed is borrowed
            static_cast<AST::ProgramBuilder *>(data)->add(AST::Node{ast});
            return true;
        } catch (...) { return false; }
    }
    void operator()(AST::Node statement) const { check(clingodl_rewrite_ast(thy, statement.to_c(), forward, builder)); }
};

int main() {
    char const *program = "&diff { 0 - x } <= 0. &diff { x - 0 } <= 4. &diff { y - x } >= 2. &diff { y - 0 } <= 4.";
    clingodl_theory_t *thy = nullptr;
    check(clingodl_create(&thy));                          // 1. create, kept alive as long as the control
    {
        Control ctl{{"1"}};
        check(clingodl_register(thy, ctl.to_c()));         // 2. register before the program is added
        {
            AST::ProgramBuilder builder{ctl};              // 3. add through the theory's rewriting
            AST::parse_string(program, Rewrite{thy, &builder});
        }
        ctl.ground({{"base", {}}});                        // 4. ground
        check(clingodl_prepare(thy, ctl.to_c()));          // 5. between ground and solve
        Handler handler{thy};
        auto handle = ctl.solve(SymbolicLiteralSpan{}, &handler, false, true);   // 6. solve
        for (auto &model : handle) {
            size_t index = 0;
            clingodl_assignment_begin(thy, model.thread_id(), &index);
            while (clingodl_assignment_next(thy, model.thread_id(), &index)) {
                clingodl_value_t value;
                clingodl_assignment_get_value(thy, model.thread_id(), index, &value);
                std::cout << Symbol(clingodl_get_symbol(thy, index)) << "=" << value.int_number << " ";
            }
        }
        std::cout << "\nsatisfiable: " << handle.get().is_satisfiable() << "\n";
    }
    clingodl_destroy(thy);
}
```

Output: `x=0 y=2` (the order of the variables is unspecified) and `satisfiable: 1`.

## Modelling

API: [`clingo-dl.h`](https://github.com/potassco/clingo-dl/blob/master/libclingo-dl/clingo-dl.h) (the whole theory API, C) and the [clingo C++ API](https://potassco.org/clingo/c-api/current/).

| Need | API |
|---|---|
| theory object | `clingodl_create(&thy)`, `clingodl_destroy(thy)` once the control is done; `clingodl_version(&major, &minor, &patch)` |
| options, before `register` | `clingodl_configure(thy, "propagate", "full")`; keys `propagate`, `propagate-root`, `propagate-budget`, `add-mutexes`, `sort-edges`, `dl-heuristic`, `shift-constraints`, `compute-components`, `rdl`; false for a bad key or value |
| register with a control | `clingodl_register(thy, ctl.to_c())` |
| add a program | `AST::ProgramBuilder builder{ctl}`, `AST::parse_string(text, callback, logger)`, and in the callback `clingodl_rewrite_ast(thy, node.to_c(), add, &builder)` as in the quick start |
| ground, then prepare | `ctl.ground({{"base", {}}})`, `clingodl_prepare(thy, ctl.to_c())` |
| solve | `ctl.solve(SymbolicLiteralSpan{}, &handler, false, true)` with a handler calling `clingodl_on_model` |
| all values of a model | `clingodl_assignment_begin`, then `clingodl_assignment_next` while true; `clingodl_get_symbol(thy, index)` is the variable, `clingodl_assignment_get_value` its `clingodl_value_t` (`.int_number` when `.type == clingodl_value_type_int`) |
| one value | `clingodl_lookup_symbol(thy, symbol.to_c(), &index)` (false if unknown), `clingodl_assignment_has_value`, `clingodl_assignment_get_value` |
| ASP constants of the data | facts in the program text, `#const n=5.` in it, or `Control ctl{{"-c", "n=5"}}`; the `char const *` arguments need to stay valid only until the control is constructed, so build a computed one in a named `std::string` first |

- **The AST callback hands you a borrowed reference.** Call `clingo_ast_acquire(ast)` before wrapping it in `AST::Node{ast}` (which releases it), or the program crashes inside the parser.
- **`ctl.add("base", {}, "&diff { x } >= 1.")` does not work**: the theory atom is not rewritten, and grounding fails with `no definition found for theory atom`. Add a program that contains `&diff` through the builder. A program with no `&diff` needs no theory at all: `Control ctl{{"0"}}; ctl.add("base", {}, text); ctl.ground({{"base", {}}});` and `for (auto &model : ctl.solve(SymbolicLiteralSpan{}, nullptr, false, true)) { ... model.symbols(ShowType::Shown) ... }`, with no handler ([plain-clingo example](../assets/cpp/plain-clingo/README.md)).
- Keep the theory alive as long as the control: create it first, destroy it last (a small struct with the two calls does it). Variables are symbols: `Id("makespan")`, `Function("start", {Number(3)})` (printed `start(3)`), or `parse_term("start(3)")`; read a symbol back with `symbol.number()`, `symbol.string()`, `symbol.name()`, `symbol.arguments()` and `symbol.to_string()`.
- **Order matters in one text.** A `#program name(v,b).` line starts a part that runs to the next `#program` line, so put facts and the base program first and the parts you ground later last.
- `ctl.solve({}, ...)` is ambiguous (two span types): write `SymbolicLiteralSpan{}`.
- Time limit: solve with `asynchronous = true`, then `handle.wait(seconds)` returns false when the model is not ready; `handle.cancel()` stops the search; `handle.model()` is the current model (false when there is none), `handle.resume()` asks for the next.

## Solving

| Want | Setting |
|---|---|
| one model (default) | `Control ctl{{"1"}}` or `ctl.configuration()["solve.models"] = "1"` |
| every model | `Control ctl{{"0"}}` |
| one model per shown answer | `ctl.configuration()["solve.project"] = "show"` |
| optimisation with proof | `ctl.configuration()["solve.opt_mode"] = "optN"` |
| threads, seed | `Control ctl{{"-t", "4"}}`, `Control ctl{{"--seed=7"}}` |

Solve result, `handle.get()` after the loop (`SolveResult`): `is_satisfiable()`, `is_unsatisfiable()` (proven), `is_exhausted()`, `is_interrupted()`, `is_unknown()`. With one model requested, `is_exhausted()` is false after a satisfiable run even though the model is complete; read `is_satisfiable()`.

Errors: clingo's C++ calls throw `std::runtime_error` (`syntax error`, `grounding stopped because of errors`) with the detail going to the logger, so pass one to the control (`Control ctl{{"1"}, logger}` with a `std::function<void(WarningCode, char const *)>`) **and to `AST::parse_string`**; without it the line and column of a syntax error are lost. A `&diff` that is not a difference constraint is accepted while the program is added, grounded and prepared, and throws `normalizing difference constraint failed: ...` when the first solve starts. A `clingodl_*` function that fails returns false: read `clingo_error_message()`.

Reading values: a model's shown atoms are `model.symbols(ShowType::Shown)`; the integer assignment is the theory's, not the model's atoms. Read it inside the loop over the models, while the model is current.

## Optimising a variable

The library has no optimiser. Add a part that bounds the variable, ground it once per improvement, and solve again until no model exists; the last value read is the optimum.

```cpp
// in the program text, after the base program:
//   #program upper(v,b).
//   &diff { v - 0 } <= b.      % for maximising: &diff { 0 - v } <= -b.  (a lower bound)
Symbol objective = Id("makespan");
int best = -1;
for (;;) {
    check(clingodl_prepare(thy, ctl.to_c()));
    bool found = false;
    {
        auto handle = ctl.solve(SymbolicLiteralSpan{}, &handler, false, true);
        for (auto &model : handle) {
            size_t index = 0;
            if (!clingodl_lookup_symbol(thy, objective.to_c(), &index)) throw std::runtime_error("no such variable");
            clingodl_value_t value;
            clingodl_assignment_get_value(thy, model.thread_id(), index, &value);
            best = value.int_number;
            found = true;
        }
        handle.get();
    }
    if (!found) break;                                       // nothing strictly better: best is the optimum
    ctl.ground({{"upper", {objective, Number(best - 1)}}});  // maximising uses best + 1
}
```

- With one model per call the loop ends in an unsatisfiable solve, and `best` is proven optimal. A cancelled solve leaves `best` as only the best found.
- The objective variable must occur in a constraint, or `clingodl_lookup_symbol` is false.
- Grounded bounds cannot be removed. To keep the problem open afterwards (to list the optimal solutions), declare the bound as an external: `#external bound(kind,v,b).` and `&diff { v - 0 } <= b :- bound(upper,v,b).`, ground the part once, and switch it on or off with `ctl.assign_external(Function("bound", {...}), TruthValue::True)` (or `False`). The [all-optimal example](../assets/cpp/all-optimal/README.md) pins the optimum this way.
- An objective on **atoms** needs no loop: `#minimize` with `opt_mode = optN` and one model requested yields the improving models, the last of them proven (`model.optimality_proven()`); `model.cost()[0]` is its value, negated for `#maximize`. See the [late-jobs example](../assets/cpp/late-jobs/README.md).
- Worked examples: [minimise](../assets/cpp/minimise/README.md), [maximise](../assets/cpp/maximise/README.md), [scheduling](../assets/cpp/scheduling/README.md).

## All solutions

Set `solve.models` to `0`: one model per answer set, each with the assignment the theory gives for it ([all-solutions](../assets/cpp/all-solutions/README.md)). The same atoms with other numbers are one model. To list the numeric solutions too, solve with one model, record it, add an integrity constraint over its values and solve again; adding rules means adding through the builder and grounding the new part:

```cpp
std::string part = "block" + std::to_string(count);
add(ctl, thy, "#program " + part + ".\n:- &diff { x - 0 } = " + std::to_string(vx) + ", &diff { y - 0 } = " + std::to_string(vy) + ".");
ctl.ground({{part.c_str(), {}}});
```

where `add` wraps the builder and rewrite steps of the quick start. See [all-assignments](../assets/cpp/all-assignments/README.md); each solution costs one more solve, and a loosely bounded variable has many values, so cap the count. All **optimal** solutions: prove the optimum, pin it with externals, then enumerate ([all-optimal](../assets/cpp/all-optimal/README.md)); with an atom objective, `optN` and `models = 0` yield the optimal models (keep those with `optimality_proven()`).

## Common issues

| Problem | Likely cause | Fix |
|---|---|---|
| Segmentation fault while adding the program | The AST reference from the callback was wrapped without `clingo_ast_acquire` | Acquire it first |
| `no definition found for theory atom: diff/0` | `ctl.add` of text with `&diff`, or `register` not called before the program | `clingodl_register` first; add through `AST::ProgramBuilder` and `clingodl_rewrite_ast` |
| Link error `undefined reference to ... CXXABI_1.3.15` | The system libstdc++ is older than the one libclingo was built with | Put `-L$PREFIX/lib` before the system paths (or set `LIBRARY_PATH`), or compile with the conda compiler |
| `error while loading shared libraries: libclingo-dl.so` | The loader cannot find the prefix | `-Wl,-rpath,$PREFIX/lib` or `LD_LIBRARY_PATH` |
| `call of overloaded 'solve(...)' is ambiguous` | An empty `{}` for the assumptions | `SymbolicLiteralSpan{}` |
| A syntax error shows only `syntax error` | No logger given to `AST::parse_string` | Pass the logger to it and to the control |
| `clingodl_assignment_next` yields nothing | The program has no constraint over a variable, or the facts landed in a `#program` part | Constrain the variables; put the base program before any `#program` line |
| `clingodl_lookup_symbol` returns false | The variable is in no constraint, or written differently (`start(3)` against `start(03)`, a string) | Build the symbol with the same term as the constraint |
| Optimisation loop does not stop | The objective is unbounded in the improving direction | Bound it in the program (`&diff { 0 - makespan } <= 0`) |
| A bound cannot be removed after the loop | It was grounded as a plain constraint | Use `#external` and `assign_external` |

## Runnable examples

Each folder under `assets/cpp/` is a standalone program with its README (compile line included).

| Example | Pattern |
|---|---|
| [satisfy](../assets/cpp/satisfy/README.md) | one model: a schedule with release times and a deadline |
| [all-solutions](../assets/cpp/all-solutions/README.md) | every model (answer set) with its assignment |
| [all-assignments](../assets/cpp/all-assignments/README.md) | every numeric solution, with a nogood over the values |
| [minimise](../assets/cpp/minimise/README.md) | minimise a variable with the bound loop |
| [maximise](../assets/cpp/maximise/README.md) | maximise a variable |
| [all-optimal](../assets/cpp/all-optimal/README.md) | prove the optimum, pin it with externals, list every optimal order |
| [infeasible](../assets/cpp/infeasible/README.md) | no model: `is_unsatisfiable()` |
| [scheduling](../assets/cpp/scheduling/README.md) | job shop from a JSON file |
| [late-jobs](../assets/cpp/late-jobs/README.md) | reified constraints and `#minimize` over atoms |
| [plain-clingo](../assets/cpp/plain-clingo/README.md) | no `&diff`: a plain control, `#minimize` with `optN`, a constant with `-c` |
