# clingo-dl (Python) — Python, ASP with difference constraints (grounding plus CDCL answer-set solving with a difference-logic propagator)

## Minimal working example (knapsack)
```python
from clingo import Control
from clingo.ast import ProgramBuilder, parse_string
from clingodl import ClingoDLTheory
program = """
value(0,6). value(1,10). value(2,12). weight(0,1). weight(1,2). weight(2,3). capacity(5).
{ take(I) : value(I,_) }.
&diff { load(0) - 0 } = 0.
&diff { load(I+1) - load(I) } = W :- take(I), weight(I,W).
&diff { load(I+1) - load(I) } = 0 :- value(I,_), not take(I).
&diff { load(I+1) - 0 } <= C :- value(I,_), capacity(C).
#maximize { V,I : take(I), value(I,V) }.
#show take/1.
"""
thy = ClingoDLTheory()
ctl = Control(["0"])
thy.register(ctl)
with ProgramBuilder(ctl) as builder:
    parse_string(program, lambda stm: thy.rewrite_ast(stm, builder.add))
ctl.ground([("base", [])])
thy.prepare(ctl)
with ctl.solve(yield_=True) as handle:
    for model in handle:
        result = (-model.cost[0], model.symbols(shown=True))
print(*result)
```

## API
- **Decision variables:** atoms by choice rules as in clingo: `{ take(I) : item(I) }.`, `1 { x(I,V) : val(V) } 1 :- item(I).`, `V = 0..9`, `#const n=4.`; integer variables are ground terms inside `&diff` (`load(3)`, `makespan`), undeclared, no domain, 32-bit; `0` is the zero node
- **Logic constraints:** `:- body.`; `h :- a, not b.`; a `&diff` atom is a literal: in a head it is enforced when the body holds, in a body it is true exactly when it holds, `late(J) :- &diff { s(J) - 0 } > D, due(J,D).` (a rule cannot read a variable's value)
- **Arithmetic constraints:** `&diff { u - v } <= c.` with `<=`, `>=`, `<`, `>`, `=`, `!=` (u ≤ v + c); `c` an integer term with `+ - *`, bound ASP variables allowed; `&diff { u - 0 } <= c` (u ≤ c), `&diff { 0 - u } <= -c` (u ≥ c); a sum, product, coefficient or third variable raises `RuntimeError` at the first solve
- **Other constraints:**
  - counting: `#count { I : p(I) }`, `#sum { W,I : take(I), weight(I,W) }` (tuples are a set: key `I` keeps equal weights), `#max`, `#min`, `L { ... } U`; bind or compare: `:- #sum { ... } > C, cap(C).`; over atoms only
  - indexing/extensional: facts are tables joined in a body
- **Objectives and solving:** `#minimize { C,I : y(I), cost(I,C) }.` / `#maximize { ... }.` over atoms (also reified `&diff` atoms); `Control(["0"])` yields improving models, keep the last (optimal once `handle.get().exhausted`); `model.cost[0]` (negated for `#maximize`); `Control(["1"])` gives one unoptimised model. A variable has no optimiser: put `#program upper(v,b). &diff { v - 0 } <= b.` last in the text; after each model `ctl.ground([("upper", [Function("makespan"), Number(best - 1)])])`, `thy.prepare(ctl)`, solve again until no model (maximise: `&diff { 0 - v } <= -b`, `best + 1`)
- **Reading values:** `ctl.solve(yield_=True, on_model=thy.on_model)`, then `thy.assignment(model.thread_id)` gives pairs `(Symbol, int)` for the variables in constraints; `i = thy.lookup_symbol(Function("makespan"))` (`None` if unknown), `thy.get_value(model.thread_id, i)`, `thy.has_value(model.thread_id, i)`; the same atoms with other numbers are one model; `thy.configure("propagate", "full")` goes before `register`; `ctl.add` of text with `&diff` fails with `no definition found for theory atom`

## Efficient modelling
Once the model is correct, these often help clingo-dl (grounding plus a difference-logic propagator):
- **Bounds:** `&diff { 0 - s(T) } <= 0` and `&diff { s(T) - 0 } <= H` from the instance; a variable without them can go negative, and a minimisation then reports a wrong optimum or never ends.
- **One atom per pair:** `{ before(I,J) } :- use(I,R), use(J,R), I < J.` with `not before(I,J)` for the other order grounds half the atoms of `1 { before(I,J); before(J,I) } 1`.
- **Edges:** `<=`, `>=`, `<`, `>` add one graph edge, `=` and `!=` two, and a `&diff` atom in a body two.
- **Objective variable:** `&diff { s(T) - makespan } <= -D :- dur(T,D).` plus the `upper` loop; `#minimize` for counts and weights of atoms, e.g. reified `late(J)`.
- **Sums:** `&diff` has no sums; `#sum` / `#minimize` weigh atoms.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://github.com/potassco/clingo-dl
