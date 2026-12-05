# Picat (cp / sat) — Picat, finite-domain constraint programming (`cp`) or SAT encoding (`sat`)

## Minimal working example (knapsack)
```picat
import cp.
main =>
    Values = [6, 10, 12], Weights = [1, 2, 3], Capacity = 5,
    N = len(Values),
    X = new_list(N), X :: 0..1,
    sum([Weights[I] * X[I] : I in 1..N]) #=< Capacity,
    Total #= sum([Values[I] * X[I] : I in 1..N]),
    solve([$max(Total)], X),
    println([Total, X]).
```

## API
- **Decision variables:** `X = new_list(N)`; `A = new_array(R, C)` (`A[I, J]`, 1-based); `X :: L..U` (also on lists and arrays); lists of lists: `L[I, J]` (not `L[I][J]`); `import cp.` or `import sat.` is required for `#=` and friends
- **Logic constraints:** `#/\`; `#\/`; `#~`; `#=>`; `#<=>` (`B #<=> (X #= 3)` reifies); constraints as 0/1 terms: `sum([X[I] #= 0 : I in 1..N]) #>= 1`
- **Arithmetic constraints:** `#=`, `#!=`, `#<`, `#=<`, `#>`, `#>=`; `sum(L)`; `sum([E : I in 1..N])`; `*`; `div`; `mod`; `abs(E)`; `max(L)`; `min(L)` (`len(L)` is a plain integer)
- **Other constraints:**
  - counting: `all_different(L)` (expression lists need `$`: `[$Q[I] - I : I in 1..N]`); `count(V, L, #=, C)`
  - indexing/extensional: `element(I, L, V)` (V = L[I], 1-based); `table_in({X, Y}, [{1, 2}, {3, 4}])`
  - ordering: `increasing(L)`
  - graph: `circuit(Next)` (1-based)
  - scheduling: `cumulative(Starts, Durations, Resources, Limit)`
- **Objectives and solving:** `solve([$min(E)], Vars)`; `solve([$max(E)], Vars)` (binds `Vars`); satisfaction: `solve(Vars)`; options combine, e.g. `[ff, $min(E)]`

Docs: https://picat-lang.org/
