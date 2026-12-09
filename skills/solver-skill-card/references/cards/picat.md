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

## Efficient modelling
First write a correct model. Then make it fast for Picat `cp`:
- **Global constraints:** `all_distinct(L)`, `circuit(Next)`, `cumulative(S, D, R, Cap)`, `element(I, L, V)`, `table_in(Vars, Tuples)` each post one built-in constraint; not pairwise `#!=` or `#\/` chains.
- **Counting:** `count(V, L, #=, C)` creates a 0/1 variable per list item, so keep lists short.
- **Linear sums:** `sum([W[I] * X[I] : I in 1..N])`; `*` of two variables, `div`, `mod`, `abs` are nonlinear; prefer linear forms.
- **Tight domains:** every variable, objective too, gets the tightest data-derived `X :: L..U` or `X :: [1, 4, 7]`.
- **Reification:** `B #<=> (X #= K)` gives a 0/1 variable B per condition.
- **Symmetry:** `increasing(L)` for interchangeable items; `lex_le(A, B)` for identical rows.
- **Search:** `solve([ff, $min(Obj)], Vars)`: `ff` takes the smallest domain first; otherwise `Vars` is labelled left to right; list deciding variables first.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://picat-lang.org/
