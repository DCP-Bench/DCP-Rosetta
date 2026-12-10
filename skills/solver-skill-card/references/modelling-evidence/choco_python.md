# Efficient modelling evidence: choco_python

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Verified by run: scratch_choco_python/t.py in localhost/dcp-eval/choco_python:v1 (podman run --rm --network=none --entrypoint python3 -v $PWD:/w:Z ... -u /w/t.py) combining intvar(list) succ + circuit + element + sum + all_different + scalar + increasing + sum(bools,"=",2) + cumulative(task, intvar(1) heights/cap) + set_min_dom_lb_search over all vars + find_optimal_solution -> output "12 [1, 2, 0]" (tour 0>1>2>0 cost 3+5+4=12, optimal).
Effect claims: single propagator per global/element/scalar: pychoco/Choco docs (https://pychoco.readthedocs.io/, constraints are one Constraint object each); times/div adding variable+propagator: they take an explicit result variable, a nonlinear propagator (docs); min_dom_lb = smallest-domain variable, lowest value (Choco DomOverWDeg/MinDom docs). Reified-pairwise warning and circuit/element/table/gcc/symmetry/sum idioms: previous evidence file (r19 timeouts from per-pair reified/times).
Removed vs earlier draft: model.mod/absolute mention and capacity-sum implied example (length).

## Claims check
Image has only native libchoco_capi.so (no Choco jar/sources); propagator-level internals cannot be inspected, only pychoco docstrings (site-packages/pychoco/...).
1. all_different/circuit/cumulative/gcc/table "each post one propagator": unverifiable here (and likely wrong: Choco allDifferent/circuit/cumulative combine several propagators) -> rewritten to "one call each, instead of decompositions" (API-level only).
2. scalar/sum "single linear constraints": rewritten as "state a whole linear relation in one call" (docstring: int_constraint_factory.py sum, 'Creates a sum constraint') -> rewritten.
3. times/div "add a variable and a nonlinear propagator": internals dropped; docstring confirms they take an explicit result variable (int_constraint_factory.py times line 315, div line 345) -> rewritten.
4. element "one propagator, not reified equality per entry": internals dropped -> rewritten.
5. min_dom_lb "smallest domain": confirmed (search_strategies.py:72 'smallest domain size to its lower bound'); wording extended to "lowest value" -> confirmed.
6. Domain, symmetry, implied bullets: no internals claims -> confirmed (unchanged).
Counts: confirmed 3 (bullets 4-6 style: search, domains, symmetry/implied), rewritten 4 (globals, linear, times/div, element), dropped 0. Idioms unchanged (only prose), constructs previously verified in scratch_choco_python/t.py.

## Earlier evidence (r20 Modelling section, replaced)

# choco_python sources
Scratch: r20/scratch_choco_python/v1.py to v4.py, run via `podman run --rm --network=none --entrypoint python3 -v $PWD:/w:Z localhost/dcp-eval/choco_python:v1 -u /w/vN.py`.

- Domains: r19 bananas lost when a stated lower bound was dropped; the old section had the enumerated domain. Enumerated form with a name needs `name=` (verified: positional name raises "ub cannot be used with a list"; `intvar([1,4,7],name="x")` + `member` -> 9 combos as expected). times-chain false unsat: REMOVED from the section (no verified fix). r19 w0 notes + v3.py reproduce false unsat on 4-factor chains; v4.py tried a tree product (ub=target and ub=T*T/4) and a chain with tight caps + increasing: all returned None (still wrong), so no alternative is recommended. The section only keeps 'avoid model.times per pair or cell' (a structure/performance point from the r19 steiner timeouts).
- Structure: r19 w2 knights_tour won only with element+circuit (A2); steiner/flow_free/basketball/still_life timeouts came from per-pair reified/times decompositions; 22 accepted models use element, 59 all_different, 17 table, 5 global_cardinality. Verified: 7-node TSP with `intvar(list)` succ domains + `circuit` + per-row `element` + min_dom search gave optimum 67 = brute force 67; gcc with closed=True over 6 vars/3 values, each twice -> 90 solutions (expected 90); count -> 6; table -> 3; all_different 5 vars/0..4 -> 120.
- Lookups: old section, card element row; element over IntVar table also runs (v2.py "element vars ok").
- Symmetry: old section; `increasing` on 3 vars 0..2 -> 10 solutions (same as chained `<=`); `lex_less_eq` on two 2-vectors -> 10 (expected 10).
- Implied: old section; `model.sum(bools,"=",k)` with k>=3 over 4 bools -> 5 solutions (correct); cumulative on tasks with unit capacity and makespan optimum 6 for three 2-long tasks (correct).
- Search: old section; r19 w0: strategies valid and kept by runner but no speedup on tsp/jobshop (neutral, kept as the single search bullet); `set_input_order_lb_search` -> [0,1,0] and `_ub_` -> [2,2,2] as expected; r19 w0 saw a JVM crash when set_dom_over_w_deg_search got only a subset of variables, hence "every decision variable".
- Not included: output-type/1-based id/spec pitfalls (not modelling levers; fixed elsewhere).

## Fix pass
Changes: (1) Lookups: index now declared bounded `idx=model.intvar(0, len(row)-1, name="i")` (was unbounded idx). (2) Structure: added "(`.post()` each)" because constraints built by model.* are free (warning "constraint is free, neither posted nor reified") unless `.post()`ed; idioms were incomplete without it. (3) Wording trims to stay <=1100. No performance claims found; "ties" ok (`increasing`/`lex_less_eq` are non-strict, tie verified).
Verification: fix_choco_python/t2.py combines intvar(list) succ + circuit + element per row + sum + bounded-idx element + global_cardinality + count + table + increasing + lex_less_eq + sum(bools,"=",2) + sum(occ,">=",4) + set_min_dom_lb_search over all vars + find_optimal_solution; run with `podman run --rm --network=none --entrypoint python3 -v $PWD:/w:Z localhost/dcp-eval/choco_python:v1 -u /w/t2.py`; output `[1, 2, 3, 0, 11, 2, 0, 1, 0, 1, 2, 2, 0, 2]` = tour 0>1>2>3>0 cost 11 (= brute-force optimum), idx=2 (d[1][2]=5), xs=0,1,0,1 (tie allowed in lex), occ=2,2,0, count=2. Without `.post()` the same program printed the free-constraint warning and wrong answers (cost 0).

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `22 [0, 1, 1]`.
