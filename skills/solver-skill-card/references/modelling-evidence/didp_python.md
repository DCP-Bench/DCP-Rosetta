# Efficient modelling evidence: didp_python

Every construct in the card's Efficient modelling section was run in the solver's image
(`dcp-eval/didp_python:v1`, didppy 0.11.1); every claim about what it becomes inside the
engine was checked against the installed docstrings.

## Claims check (docstrings of didppy 0.11.1)
- Dual bound: `CABS` docstring: "performs CABS using the dual bound as the heuristic function"; `f_operator`: "Operator to combine a g-value and the dual bound to compute the f-value". Confirmed as "prunes on g + bound". "0 proves optimality slowly": solver-selection guide (CABS slow to prove optimality) plus the readiness fixture `optimization_timeout` (60-city TSP, bound 0, not proven in 3 s); stated as a construct, no number.
- Small state / duplicates merge: `CABS` docstring: "By default, this solver only keeps states in the current layer to check for duplicates." Confirmed.
- Dominance: `add_int_resource_var` docstring: "if the values of non-resource variables are the same, a state having equal or better resource variable values must lead to an equal or better solution". Confirmed.
- Progress / layers: `CABS` docstring: "CABS searches layer by layer, where the i th layer contains states that can be reached with i transitions" and `keep_all_layers` otherwise. Confirmed.
- Order symmetry: a precondition only; no engine claim.
- Forced moves: `add_transition(forced=True)`; forced-transitions tutorial: applied first whenever applicable (verified: a forced transition of cost 7 is taken over a cheaper path, probes/semantics.py in the didp setup workspace).
Counts: confirmed 5, no engine claim 1, dropped 0.

## Evidence base
The toy-test programs of two rounds (18/18 each, `generation/runs/didp-setup-20261208/setup/didp_python/setup-001/add-solver-workspace/round-*/models/`): jobshop ft06 needed resource variables plus a max-of-remaining-work dual bound with `FOperator.Max` (0.5-3 s); graph colouring opened colours in order; knapsack used a resource variable for the capacity left.

## Verification
`card_forms.py` (scratchpad, run with `docker run --rm --network none --entrypoint python dcp-eval/didp_python:v1`): one graph-colouring model with every API form of the card combined (element/set/resource vars, set and bool tables, `t[e, j]`, state function, local-variable `filter`/`sum`, `if_then_else`, `abs`/`dp.min`/`//`/`%`, ordered colours `opened >= c` and `last <= v`, a forced transition, state constraint, dual bound, `t.apply` replay): `colours 3 True` on a graph containing a triangle (chromatic number 3). The card's example prints `22 [False, True, True]`.

## Update: spanning-tree bound
Dual bound bullet now names `dp.minimum_spanning_tree(unvisited.add(loc).add(0), dist)` (returns an `IntExpr`). Evidence: in the didp-pilot-20261208 campaign a TSP model with only the cheapest-incoming-arc bound timed out (180 s) on a 30-city instance and solved in 0.5 s with this bound added; on 18 random cities 1.86 s → 0.03 s, and 30 cities in 7.6 s (scratchpad lessons.py, in `dcp-eval/didp_python:v1`).

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `22 [False, True, True]`.
