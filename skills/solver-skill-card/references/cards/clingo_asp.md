# clingo (ASP) — ASP in clingo syntax, grounding plus CDCL answer-set solving

## Minimal working example (knapsack)
```
value(0,6). value(1,10). value(2,12). weight(0,1). weight(1,2). weight(2,3). capacity(5).
{ take(I) : value(I,_) }.
:- #sum { W,I : take(I), weight(I,W) } > C, capacity(C).
#maximize { V,I : take(I), value(I,V) }.
#show take/1.
```
Optimum 22 (clingo reports cost -22 for `#maximize`), answer `take(1) take(2)`.

## API
- **Decision variables:** a choice rule over a domain predicate: `{ take(I) : item(I) }.` (any subset); `1 { x(I,V) : val(V) } 1 :- item(I).` (exactly one value per `I`); bounds `L { ... } U`; `V = 0..9` and `(a;b)` pools give domains; `#const n=4.`
- **Logic constraints:** integrity constraint `:- body.` forbids the body; rules `h :- a, not b.` (default negation `not`; every variable must occur in a positive body literal); `h :- a ; b.` conjunction
- **Arithmetic constraints:** comparisons `=`, `!=`, `<`, `<=`, `>`, `>=` between terms; `+ - * / \ **` and `|X|` (integer division, `\` is modulo); ranges `I = 0..n-1`
- **Other constraints:**
  - counting: `#count { I : x(I,V) }` as a term (`N = #count { ... }`) or as a bound `:- #count { I : z(I) } > 3.`, `:- 1 #count { ... } 1.`
  - sums: `#sum { C,I : y(I), cost(I,C) }` (elements are tuples `weight,key`; the key keeps equal weights as separate terms); `#max { V : p(V) }`, `#min { V : p(V) }`
  - indexing/extensional: facts are tables; join them in a body `:- x(I,V), cost(I,C), ...`; `_` is the anonymous variable
- **Objectives and solving:** `#minimize { C,I : y(I), cost(I,C) }.` / `#maximize { ... }.` (tuple elements as in `#sum`); `#show p/2.` selects printed predicates, `#show t(I) : y(I).` prints derived terms; `#project p/1.`

## Efficient modelling
Once the model is correct, these often help clingo (grounder gringo + solver clasp):
- **Aggregates:** `L { x(I,V) : d(I,V) } U`, `#count`, `#sum` state a bound once; hand-written pairwise rules `:- x(I,V), x(J,V), I < J.` ground to n^2 rules.
- **Domains:** `dom(I,0..U) :- ub(I,U).  1 { x(I,V) : dom(I,V) } 1 :- item(I).` from each item's own bound gives fewer atoms than one global max (atoms = items x domain).
- **Small grounding:** helper predicates for long bodies and joins: `tot(S) :- S = #sum { W*V,I : x(I,V), w(I,W) }.  :- tot(S), cap(C), S > C.`
- **Wide ranges:** order encoding `{ ge(I,T) } :- win(I,T).  :- ge(I,T+1), not ge(I,T), win(I,T).` has one atom per threshold.
- **Objective:** `#minimize { C*V,I : x(I,V), cost(I,C) }.` or `:~ y(I), cost(I,C). [C@2,I]`; `@P` gives lexicographic levels.
- **Symmetry:** for interchangeable items `:- x(I,V), x(I+1,W), item(I+1), V > W.`
- **Implied:** `:- #count { I : y(I) } != N, total(N).`.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://potassco.org/clingo/
