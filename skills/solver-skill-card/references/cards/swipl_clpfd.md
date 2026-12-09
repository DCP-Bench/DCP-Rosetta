# SWI-Prolog CLP(FD) (Prolog) — SWI-Prolog Prolog, finite-domain constraint programming with propagation and labeling

## Minimal working example (knapsack)
```prolog
:- use_module(library(clpfd)).
main :-
    Values = [6, 10, 12], Weights = [1, 2, 3], Capacity = 5,
    length(Xs, 3), Xs ins 0..1,
    scalar_product(Weights, Xs, #=<, Capacity),
    scalar_product(Values, Xs, #=, Total),
    labeling([max(Total)], Xs),
    format("~w ~w~n", [Total, Xs]).
:- initialization((main, halt)).
```

## API
- **Decision variables:** `X in L..U`; `Xs ins L..U` (list); domains join with `\/`, e.g. `X in 1..3 \/ 7..9`; `length(Xs, N)`; `numlist(1, N, L)`; `nth0(I, L, X)` / `nth1(I, L, X)`; `maplist(Goal, L1, L2)`; `foldl(G, L, S0, S)`; `transpose(Rows, Cols)`; `fd_dom(X, D)`, `fd_inf(X, Min)`, `fd_sup(X, Max)`, `fd_size(X, N)`
- **Logic constraints:** `#/\`, `#\/`, `#\ P` (not), `P #\ Q` (xor), `P #==> Q`, `P #<== Q`, `P #<==> Q`; reify with `B #<==> (X #> 2)` (`B` in `0..1`)
- **Arithmetic constraints:** `#=`, `#\=`, `#<`, `#=<`, `#>`, `#>=`; expressions `+ - *`, `//`, `div`, `mod`, `rem`, `abs(E)`, `min(A, B)`, `max(A, B)`, `A^B`
- **Other constraints:**
  - counting: `all_distinct(Xs)`; `all_different(Xs)` (weaker); `sum(Xs, #=, S)`; `scalar_product(Cs, Xs, #=<, S)` (constant `Cs`); `global_cardinality(Xs, [Val-Count, ...])`
  - indexing/extensional: `element(I, List, V)` (1-based); `tuples_in([[X, Y]], Tuples)`; `automaton(Seq, [source(a), sink(b)], [arc(a, 0, b), ...])`
  - ordering: `lex_chain([Xs, Ys])`; `chain(Xs, #=<)` (also `#<`, `#>=`, `#>`)
  - graph: `circuit(Succs)` (1-based successors, one Hamiltonian cycle)
  - scheduling: `cumulative([task(Start, Dur, End, Use, Id), ...], [limit(Cap)])`; `disjoint2([r(X, W, Y, H), ...])`
- **Objectives and solving:** `labeling(Options, Vars)`, `label(Vars)`; options `ff`, `ffc`, `min`, `max`, `leftmost` (variable selection, one of), `up`, `down`, `step`, `enum`, `bisect` (value order or branching), `min(Expr)`, `max(Expr)` (optimise: first solution found is optimal, more on backtracking); `findall(Xs, label(Xs), All)` enumerates; all labelled variables need finite domains (otherwise instantiation error)

## Efficient modelling
First write a correct model. Then make it fast for SWI-Prolog CLP(FD):
- **Globals:** `all_distinct(Xs)` propagates more than `all_different` or pairwise `#\=`; also `circuit(Succ)`, `cumulative`, `tuples_in`. `global_cardinality(Xs, [1-C1,2-C2])` forces every X to be a listed key, so list all values.
- **Linear:** `sum(Xs, #=, S)`, `scalar_product(Ws, Xs, #=, T)` with a variable or integer right side post one linear propagator; other right sides are split into steps.
- **Tight domains:** tight `X in L..U`, `Xs ins L..U`; `Obj in Lo..Hi, Obj #= Expr`.
- **Lookups:** `I in 1..N, element(I, Row, V)` posts a reified implication per position plus a propagator; keep rows short.
- **Symmetry:** interchangeable items `chain(Xs, #=<)`; `lex_chain([Row1, Row2])`.
- **Implied constraints:** redundant `sum(Xs, #=, S)` beside per-group counts.
- **Search:** `labeling([ff, min(Obj)], Vars)`; `ff` = smallest domain first; try `down` if slow.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://www.swi-prolog.org/man/clpfd.html
