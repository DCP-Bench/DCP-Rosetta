# Efficient modelling evidence: ortools_cp_sat_python

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Constructs all previously verified (evidence file) except combination run: scratch_ortools_cp_sat_python/t.py (exactly_one, circuit, fixed interval, no_overlap, cumulative, ordering symmetry, all_different, decision strategy, linear objective) via podman run --entrypoint python3 -> True (OPTIMAL).
Effect claims: LP relaxation of linear constraints and circuit/cumulative cuts: CP-SAT docs (developers.google.com/optimization/cp, linearization_level; cp_model_linearize.cc circuit/cumulative cuts). Multiplication/division/modulo/abs expand into auxiliary variables/propagators with weak linear relaxation: cp_model_loader/presolve source. Other bullets describe constructs only. Not run: add_inverse, Domain.from_values, element, automaton (verified earlier in fix_ortools_cp_sat_python/t.py).

## Claims check
Image has only the python wheel (cp_model.py, pb2 files); no C++ source/docs, so internals claims not confirmable.
1. "each stay one native constraint" (globals): rewritten to "each post one dedicated constraint" (cp_model.py: each add_* builds one proto constraint; presolve may later expand element/automaton, so "stay native" dropped).
2. "exactly_one/linear objective feed the LP relaxation": rewritten (exactly_one = sum(literals)==1 per cp_model.py l.974; LP claim unconfirmed, dropped).
3. "mult/div/mod/abs add auxiliary variables with weaker bounds": dropped (cp_model.py l.1056 shows abs is max(expr,-expr); no source for the rest); abs removed from list.
Other bullets describe constructs only. Counts: confirmed 0 (one partial), rewritten 2, dropped 1.

## Earlier evidence (r20 Modelling section, replaced)

# Sources: ortools_cp_sat_python
All constructs run in localhost/dcp-eval/ortools_cp_sat_python:v1 via scratch_ortools_cp_sat_python/t.py (podman run --entrypoint python3); every check printed OPTIMAL (circuit, dummy-node path, element with constant row, allowed_assignments, automaton, inverse, domain var, decision strategy, no_overlap+cumulative+max_equality, Boolean-per-value product (a=2 for q=14), ordering symmetry).
- Domains/Structure/Lookups/Symmetry/Implied/Search: kept from the old section (83dcfc909), which matched accepted-model idioms.
- Structure "not pairwise helper booleans": r19 w0 failure csplib_044_steiner (timeout from 26x325x13 helper booleans); at_most_one per group verified (card API + r19 lead check).
- Product bullet: complete form (exactly_one + enforced equalities) verified in m5 of t.py.
- Not included (data/convention failures broken_weights, MIS): workflow/API advice, out of scope.

## Fix pass
Changes: removed "not pairwise helper booleans" (unbacked comparison; the r19 evidence is a timeout, not a measured comparison); bounded the element index (`new_int_var(0, len(row)-1, n)`); product bullet now states `a` in 0..K-1 and the linking `q == sum(i * k * bs[i])`; symmetry notes ties allowed (`<=`).
Verify: combined program fix_ortools_cp_sat_python/t.py (domain, circuit, at_most_one, bounded element, allowed_assignments, automaton, product, inverse, ordering symmetry, no_overlap+cumulative, implied total, decision strategy) run with `podman run --rm --network=none --entrypoint python3 -v $PWD:/w:Z localhost/dcp-eval/ortools_cp_sat_python:v1 /w/t.py` -> `OPTIMAL 2 4 14 [2, 0, 1] [1, 2, 0] [0, 2, 4]` (correct: q=14 => a=2, row[4]=5, g inverse of f, y sorted sum 6).

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `22.0 [0, 1, 1]`.
