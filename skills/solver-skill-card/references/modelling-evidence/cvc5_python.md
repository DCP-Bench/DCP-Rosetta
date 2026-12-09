# Efficient modelling evidence: cvc5_python

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Constructs (Distinct, Sum, <=, Or set, bounded Array lookup, Sum(If) product) verified earlier (evidence file, fix pass). Re-run in scratch_cvc5_python/t.py with SolverFor("QF_LIA"): `sat [1, 3, 2, 4, 3, 7]` via podman run --rm --network=none --entrypoint python3 -v $D:/w:Z localhost/dcp-eval/cvc5_python:v1 /w/t.py.
Effect claims are generic SMT description (theory solvers, atoms count), not measured; Distinct slowness of one-hot from r19 evidence (not re-measured); implied-sum claim is general SMT practice, phrased softly. QF_LIA rejects arrays: from evidence fix pass.

## Claims check
- Bounds bullet: "unbounded Int leaves search open-ended" -> rewritten (no internals; now just "so no Int is unbounded"). Or-of-equalities is a plain construct.
- Distinct over bounded Ints vs one-hot grid: describes constructs only, no internals -> confirmed by run (claims_cvc5_python/t.py, sat).
- Linear vs nonlinear: factual statement of arithmetic class; Sum(If) case-split run sat -> confirmed by run.
- Array lookup + "QF_LIA rejects arrays": confirmed by run (RuntimeError: logic QF_LIA doesn't include THEORY_ARRAYS); default c5.Solver() gave sat.
- Symmetry ordering, implied Sum: describe constructs only; run sat -> confirmed.

## Earlier evidence (r20 Modelling section, replaced)

# cvc5_python sources
- Domains: old section; r19 w0 timeouts (killer_sudoku, magic_hexagon) from loose/one-hot models. Verified: scratch t.py test 1 printed `sat [1, 3, 2, 4]` (bounds, Or set).
- Structure: Distinct used in 55 accepted models; r19 w0 lead: magic_hexagon one-hot Bool + Sum(If) timed out. Verified in test 1 (Distinct over IntVector). Slowness claim is from r19 evidence, not re-measured.
- Lookups: old section. Verified test 2: `sat 2` (t[i]==9 over row [5,7,9,11]). Flattening is plain index arithmetic.
- Linearisation: r19 cmo_2012 timeout on nonlinear a*b==n*n. Verified test 3: `sat 3 7` (case-split product == 21).
- Symmetry: old section; test 1.
- Implied/count: old section; tests 1, 5 (`sat`). Bool preference is a mild claim from SMT practice; test 4 shows Sum(If) on Bool also works.
- Command: podman run --rm --network=none --entrypoint python3 -v scratch:/w:Z localhost/dcp-eval/cvc5_python:v1 /w/t.py
- No objective bullet: card is satisfaction-only.

## Fix pass
Changes: Linearisation now names c5.Solver()/QF_ALIA for array models (QF_LIA rejects arrays); Lookups bounds index i; Symmetry uses <= (< only if distinct); dropped "much slower" claim and the Bool-vs-Int count preference (no evidence); 0/1 vars stated bounded.
Verified: fix_cvc5_python/t.py combines Distinct, Sum, <=, Array lookup with bounded i, Sum(If) product, Or set, 0/1 count in one model, run via `podman run --rm --network=none --entrypoint python3 -v $PWD:/w:Z localhost/dcp-eval/cvc5_python:v1 /w/t.py`.
Output: `QF_ALIA sat 2 3 7` / `QF_AUFLIA sat 2 3 7` / `None sat 2 3 7` (i=2, a=3, b=7, correct).

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `[9, 5, 6, 7, 1, 0, 8, 2]`.
