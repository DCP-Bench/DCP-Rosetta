# clingo-dl (C++) — C++, ASP with difference constraints (grounding plus CDCL answer-set solving with a difference-logic propagator)

## Minimal working example (knapsack)
```cpp
#include <clingo-dl.h>
#include <clingo.hh>
#include <iostream>
using namespace Clingo;
static bool forward(clingo_ast_t *ast, void *builder) {
  clingo_ast_acquire(ast);
  static_cast<AST::ProgramBuilder *>(builder)->add(AST::Node{ast});
  return true;
}
int main() {
  char const *program = R"(
value(0,6). value(1,10). value(2,12). weight(0,1). weight(1,2). weight(2,3). capacity(5).
{ take(I) : value(I,_) }.
&diff { load(0) - 0 } = 0.
&diff { load(I+1) - load(I) } = W :- take(I), weight(I,W).
&diff { load(I+1) - load(I) } = 0 :- value(I,_), not take(I).
&diff { load(I+1) - 0 } <= C :- value(I,_), capacity(C).
#maximize { V,I : take(I), value(I,V) }.
#show take/1.
)";
  clingodl_theory_t *thy;
  clingodl_create(&thy);
  Control ctl{{"0"}};
  clingodl_register(thy, ctl.to_c());
  {
    AST::ProgramBuilder builder{ctl};
    AST::parse_string(program, [&](AST::Node stm) { clingodl_rewrite_ast(thy, stm.to_c(), forward, &builder); });
  }
  ctl.ground({{"base", {}}});
  clingodl_prepare(thy, ctl.to_c());
  int64_t best = 0;
  SymbolVector shown;
  auto handle = ctl.solve();
  for (auto &model : handle) {
    best = -model.cost()[0];
    shown = model.symbols();
  }
  std::cout << best << " " << SymbolSpan(shown) << std::endl;
  clingodl_destroy(thy);
}
```

## API
- **Decision variables:** ASP text; atoms by choice rules as in clingo: `{ take(I) : item(I) }.`, `1 { x(I,V) : val(V) } 1 :- item(I).`; integer variables are ground terms inside `&diff` (`load(3)`, `makespan`), undeclared, no domain, 32-bit; `0` is the zero node
- **Logic constraints:** `:- body.`; `h :- a, not b.`; a `&diff` atom is a literal: in a head it is enforced when the body holds, in a body it is true exactly when it holds, `late(J) :- &diff { s(J) - 0 } > D, due(J,D).`
- **Arithmetic constraints:** `&diff { u - v } <= c.` with `<=`, `>=`, `<`, `>`, `=`, `!=` (u ≤ v + c); `c` an integer term (`H - D`); `&diff { u - 0 } <= c` (u ≤ c), `&diff { 0 - u } <= -c` (u ≥ c); a sum, product, coefficient or third variable throws `std::runtime_error` at the first solve
- **Other constraints:**
  - counting: `#count { I : p(I) }`, `#sum { W,I : take(I), weight(I,W) }` (tuples are a set: key `I` keeps equal weights), `#max`, `#min`; compare with a bound `:- #sum { ... } > C, cap(C).`; atoms only
- **Objectives and solving:** `#minimize { C,I : y(I), cost(I,C) }.` / `#maximize { ... }.` over atoms (reified `&diff` atoms too); `Control ctl{{"0"}}` yields improving models, keep the last (optimal once `handle.get().is_exhausted()`); `model.cost()[0]` (negated for `#maximize`); `{"1"}` gives one unoptimised model. A variable has no optimiser: add `#program upper(v,b). &diff { v - 0 } <= b.` last; after each model `ctl.ground({{"upper", {Id("makespan"), Number(best - 1)}}})`, `clingodl_prepare`, solve again until no model (maximise: `&diff { 0 - v } <= -b`, `best + 1`)
- **Reading values:** a `SolveEventHandler` whose `on_model(Model &m)` returns `clingodl_on_model(thy, m.to_c())`, passed as `ctl.solve(SymbolicLiteralSpan{}, &h, false, true)`; then `clingodl_assignment_begin(thy, model.thread_id(), &i)` and `while (clingodl_assignment_next(thy, model.thread_id(), &i))` with `clingodl_assignment_get_value(thy, model.thread_id(), i, &v)` (`v.int_number`), `Symbol(clingodl_get_symbol(thy, i))`; `clingodl_lookup_symbol(thy, Id("makespan").to_c(), &i)` (false if unknown); `ctl.solve({}, ...)` is ambiguous
- **Setup:** `clingodl_configure(thy, "propagate", "full")` goes before `clingodl_register`; without `clingo_ast_acquire` in `forward` the program segfaults; `ctl.add` of text with `&diff` fails (`no definition found for theory atom`); link `-lclingo-dl -lclingo`

## Efficient modelling
Once the model is correct, these often help clingo-dl (grounding plus a difference-logic propagator):
- **Bounds:** `&diff { 0 - s(T) } <= 0` and `&diff { s(T) - 0 } <= H` from the instance; a variable without them can go negative, and a minimisation then reports a wrong optimum or never ends.
- **One atom per pair:** `{ before(I,J) } :- use(I,R), use(J,R), I < J.` with `not before(I,J)` for the other order grounds half the atoms of `1 { before(I,J); before(J,I) } 1`.
- **Edges:** `<=`, `>=`, `<`, `>` add one graph edge, `=` and `!=` two, and a `&diff` atom in a body two.
- **Objective variable:** `&diff { s(T) - makespan } <= -D :- dur(T,D).` plus the `upper` loop; `#minimize` for counts and weights of atoms.
- **Sums:** `&diff` has no sums; `#sum` / `#minimize` weigh atoms.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://github.com/potassco/clingo-dl
