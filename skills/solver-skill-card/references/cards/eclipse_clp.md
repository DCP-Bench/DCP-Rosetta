# ECLiPSe (ic) — ECLiPSe Prolog, finite-domain constraint programming with branch and bound

## Minimal working example (knapsack)
```prolog
:- lib(ic).
:- lib(branch_and_bound).
main :-
    Values = [6, 10, 12], Weights = [1, 2, 3], Capacity = 5,
    length(Xs, 3), Xs :: 0..1,
    sum(Weights * Xs) #=< Capacity,
    Total #= sum(Values * Xs),
    Cost #= -Total,
    minimize(labeling(Xs), Cost),
    printf("%Dw %Dw%n", [Total, Xs]).
```

## API
- **Decision variables:** `X :: L..U` (also on lists); `length(Xs, N)`; `nth1(I, Xs, X)` (needs `:- lib(listut).`); loops `( foreach(X, Xs), param(K) do Goal )` (outer variables only via `param`)
- **Logic constraints:** `C1, C2` (and); `C1 or C2`; `C1 => C2`; `B #= (X #= V)` (reification)
- **Arithmetic constraints:** `#=`, `#\=`, `#<`, `#=<`, `#>`, `#>=`; `sum(Xs)`; `sum(Ws * Xs)` (weighted); `*`; `abs(E)`; `min(X, Y)`; `max(X, Y)` (no `mod` on variables in `ic`)
- **Other constraints:**
  - counting: `alldifferent(Xs)`
  - indexing/extensional: `element(I, List, V)` (1-based); `table([Xs], Tuples)` (needs `:- lib(ic_mdd).`)
  - graph: `circuit(Succs)` (1-based)
  - scheduling: `cumulative(Starts, Durations, Usages, Capacity)` (needs `:- lib(ic_edge_finder).`)
- **Objectives and solving:** `minimize(labeling(Vars), Cost)` (maximise with `Cost #= -Total`); satisfaction: `labeling(Vars)`; `search(Vars, 0, first_fail, indomain, complete, [])` (from `lib(ic)`); print with `printf("%Dw%n", [X])` (`D` disables the 20-element `print_depth` truncation)

## Efficient modelling
Once the model is correct, these often help ECLiPSe `ic` (bounds propagation, branch and bound):
- **Stronger globals:** `:- lib(ic_global).` + `:- import alldifferent/1 from ic_global.` propagates more than `ic`'s; `occurrences(V, Xs, N)`, `circuit(Succ)` (`ic_global`), `table([Xs], Tuples)` (`ic_mdd`).
- **Scheduling:** `:- lib(ic_edge_finder).` before `cumulative(Starts, Durs, Uses, Cap)` propagates more than `ic_cumulative`.
- **Lookups:** one `element(I, Row, V)` per row, `I :: 1..N`; a small-domain factor can be split as `(L #= K) => (C #= K * P)` per value K, an alternative to `C #= L * P`.
- **Domains:** tight `X :: L..U`.
- **Symmetry:** (`ic_global`) for interchangeable items `ordered(=<, Xs)`; for identical rows `lex_le(RowA, RowB)`.
- **Implied:** `sum(Bs) #= K` over a partition, Σ capacity ≥ Σ demand.
- **Search:** `search(Vars, 0, first_fail, indomain_split, complete, [])` in `minimize(..., Cost)`, deciding variables first.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://eclipseclp.org/doc/
