# Efficient modelling evidence: gurobipy_python

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Bullets are general MIP knowledge (LP bound strength: tight bounds/big-M, disaggregated links, max via m>=x); no engine-internal claims beyond "linear rows feed the LP" and "general/quadratic constraints are beyond plain LP rows" (docs: General constraints / Quadratic constraints).
Verified combined model (assignment, disaggregated links, big-M row, m>=t, ordering, quicksum implied total) in image: `podman run --rm --network=none --entrypoint python3 -v $PWD:/w:Z localhost/dcp-eval/gurobipy_python:v1 /w/t.py` -> "True 12.0". Indicator, abs_/max_/and_ forms verified in earlier evidence.

## Claims check
1. linear rows (sum/quicksum) used by LP bound: confirmed (standard LP/MIP semantics; Gurobi docs, linear constraints).
2. x*y, abs_, max_, and_ are quadratic/general constraints, not plain LP rows: confirmed (Gurobi docs: Quadratic constraints, General constraints); no internals stated.
3. indicator "carries no LP strength of its own": rewritten (internal handling not confirmed; presolve may convert); now only states no M needed vs plain linear big-M row.
4. tight lb/ub shrink LP relaxation and big-M: confirmed (general MIP fact, not engine-internal).
5. disaggregated links, m>=x, symmetry, implied totals: confirmed as general MIP modelling; no internals claimed.
Rerun combined model in image: see claims_gurobipy_python/t.py output.

## Earlier evidence (r20 Modelling section, replaced)

# gurobipy_python sources
- Domains/one-hot, Structure (all-different, tour), Lookups, Symmetry, Implied: carried over from old section (83dcfc909); r19 w0 lead shows 27/30 accepted, the only modelling-related failures were licence-size (excluded, harness fact) and an id-base issue (data convention, excluded). Accepted models: `>>` indicators in 19/164, gp.abs_ 3, gp.and_ 2, gp.max_ 2.
- Verified in image (scratch_gurobipy_python/t.py, `podman run --entrypoint python3`): tour with MTZ-by-indicator -> "tour 8.0"; one-hot alldiff with linking -> "alldiff 2.0"; indicator disjunction + binary*value indicators -> "disj 0.0 1.0"; `gp.and_`/`gp.or_` -> "andor 1.0 1.0"; semi-continuous big-M check -> "semi 9.0".
- Objective forms: `gp.max_` with expression args raises "Invalid data in vars array" (so the bullet uses `m >= x` per x); `m >= expr` constraints verified in the disj run.
- Disjunctions bullet: indicator form verified in the disj run (status optimal); replaces the big-M disjunction advice from pulp section.

## Fix pass
Changes: tour order vars given explicit bounds `lb=0, ub=n-1` and node count n; `j != 0` clarified; disjunction notes bounded `s1`,`s2`; symmetry now `x[i] <= x[i+1] for i in range(n-1)` (ties allowed, bounded index; strict `+1` only if values must differ); implied-constraint example uses `cap_vars` (a quicksum of variables). No performance claims present.
Verified: combined program fix_gurobipy_python/t.py (one-hot+alldiff+strict order, 4-node tour, indicator disjunction, binary*value, and_, max, quicksum objective) via `podman run --rm --network=none --entrypoint python3 -v $PWD:/w:Z localhost/dcp-eval/gurobipy_python:v1 /w/t.py` -> `2 13.0 [1.0, 2.0, 3.0] 1.0 5.0 3.0 0.0` (optimal; values correct).

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `22 [0, 1, 1] (with the evaluator's licence binding)`.
