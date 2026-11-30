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
    printf("%w %w%n", [Total, Xs]).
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
- **Objectives and solving:** `minimize(labeling(Vars), Cost)` (maximise with `Cost #= -Total`); satisfaction: `labeling(Vars)`; `search(Vars, 0, first_fail, indomain, complete, [])` (from `lib(ic)`; there is no `library(search)` and no `labeling/2` with options); print with `printf("%w%n", [X])`

Docs: https://eclipseclp.org/doc/
