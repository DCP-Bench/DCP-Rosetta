# Efficient modelling evidence: z3_python

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Run (scratch_z3_python/t.py in localhost/dcp-eval/z3_python:v1): bounded Ints, Distinct, PbLe, AtMost, bounded tot with Sum-of-If, Optimize.maximize -> see output in transcript (sat expected).
Effect claims: linear simplex vs nonlinear solver, Pb/cardinality theory, array theory: general Z3 knowledge (z3 docs/guide: arithmetic, nlsat). Unbounded Int claim: general SMT. Constructs kept from verified evidence file; Or-table/Array/symmetry/implied/objective unchanged from verified section. Distinct vs pairwise: construct only, no stronger claim.

## Claims check
Run: claims_z3_python/t.py, m.py in localhost/dcp-eval/z3_python:v1 (z3 5.1.0); m.py combined model -> sat.
1. "simplex-based theory" for linear: REWRITTEN. Param help lists arith.solver default 6 "lra solver"; simplex is option 2 only -> internals claim dropped.
2. "nonlinear much slower": REWRITTEN to doc text of smt params arith.nl.nra: "call nra_solver when incremental linearization does not produce a lemma" (confirmed). "much slower" dropped.
3. "unbounded Ints leave infinite search space": DROPPED (unverified), now only "finite domain".
4. "PbEq/PbLe/AtMost = pseudo-Boolean/cardinality": CONFIRMED by stats 'pb predicates'/'pb propagations' and params pb.conflict_frequency "Pseudo-Boolean theory".
5. "Sum-of-If mixes theories": DROPPED; stats show Sum-of-If also yields pb predicates.
6. "Or-table avoids array theory": REWRITTEN to "no arrays needed" (construct fact).
7. Distinct, objective, symmetry: no internals claim.

## Earlier evidence (r20 Modelling section, replaced)

# z3_python sources
All verified in localhost/dcp-eval/z3_python:v1 via `podman run --rm --network=none --entrypoint python3 -v scratch_z3_python:/w:Z ... /w/t.py` (one script, outputs sat for each).
- Domains: old section + Or-of-values test (sat, a=5 with a>3). Bool for 0/1 is idiom from accepted models (PbEq/AtMost use Bool).
- Structure: accepted models use Distinct 71x, PbEq 38x, AtMost 17x; r19 csplib_044_steiner timeout used Sum-of-If instead of Pb. Tests: Distinct+order sat; PbEq/PbLe sat; AtMost/AtLeast sat; disjunctive scheduling with Optimize minimize(mk) sat, value 9.
- Lookups: Array equalities + arr[i]==9 gave i=2 (sat); Or-of-And tuple table sat (u=2,w=3).
- Linear form: r19 pythagorean_triplet timeout (c not substituted); substituted form with p*p+q*q==c*c sat (p=200,q=375). Product-avoidance is general SMT knowledge (nonlinear integer arithmetic), r19 cmo_2012/csplib_005 timeouts.
- Objective: r19 tsp/csplib_005 timeouts with Optimize over big sums; bounded tot var maximize sat, value 7.
- Symmetry, implied: old section, kept.
- Note: s.add(list, other) mixes fail; omitted as an API matter.

## Fix pass
Ran one combined program (Int bounds, Or-values, Distinct + `x[i] <= x[i+1]`, PbEq/AtMost/PbLe, no-overlap + bounded mk + Optimize.minimize, c = total-a-b, Array lookup with bounded idx, tuple Or-table, bounded tot) in localhost/dcp-eval/z3_python:v1 (`podman run --rm --network=none --entrypoint python3 -v fix_z3_python:/w:Z ... /w/t.py`): output `sat`, mk=9, idx=5, all constraints satisfied.
Changes: bounded lookup index (`0 <= idx < len(row)`); symmetry ordering `<` -> `<=` (ties allowed); objective/makespan variables stated bounded; removed "not Sum(If)" comparison (no evidence for performance claim); shortened Array add to a loop form.

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `22 [False, True, True]`.
