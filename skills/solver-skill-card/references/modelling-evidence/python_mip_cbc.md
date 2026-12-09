# Efficient modelling evidence: python_mip_cbc

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Constructs all from verified evidence file (one-hot+channel, order, tour, AND/max/abs, disjunction, implied) plus scratch_python_mip_cbc/t.py run in image: one-hot alldiff + x[i]<=x[i+1] -> [1,2,3,4]; sparse arc dict -> 3 vars.
xsum claim: run in image, 20000 vars: xsum 0.041s vs sum 0.890s (~20x).
LP-relaxation claims (loose big-M weakens bound, assignment rows, symmetry, implied totals): general MIP/CBC branch-and-cut knowledge (CBC is LP-based; https://python-mip.readthedocs.io/). Not separately timed.

## Claims check
(source: mip/model.py, mip/entities.py, mip/cbc.py in image site-packages)
1. xsum builds one LinExpr; builtin sum slower -- confirmed: entities.py LinExpr.__add__ does result = self.copy() per addition (quadratic); model.py:1608 xsum accumulates into one LinExpr; ~20x run measured. Wording now says "copies the expression per term".
2. Assignment row is a plain LP row -- confirmed: constraints go to Cbc_addRow (cbc.py:1465) as a linear row.
3. CBC is LP-based branch and cut -- confirmed (Cbc_solve, cbc.py:1261; CBC docs).
4. Loose big-M weakens LP relaxation, linearisation, symmetry, implied totals -- model-level mathematical statements, no engine-internals claim; confirmed as general MIP fact.
5. Few binaries / tight bounds / one-hot -- describe constructs only; no internals claimed.
Counts: confirmed 3, rewritten 1 (xsum wording), dropped 0.

## Earlier evidence (r20 Modelling section, replaced)

Evidence: old card section (kept: domains, structure, implication, symmetry, implied); r19 leads: failures were timeouts from large one-hot/big-M formulations (big_bang2, broken_weights, magic_hexagon, steiner, de_bruijn), so bounded integers, small M, binaries only where possible. Style matched to pulp_cbc section.
Verification: scratch t.py in podman image python_mip_cbc:v1 (entrypoint python3):
1 one-hot alldiff + channel + ordering -> "alldiff [1, 2, 3, 4]"
2 MTZ tour (n=5, start 0, o in [1,n-1]) -> "tour 10 10" (matches brute force)
3 AND, max, abs, disjunction big-M -> "lin 1.0 7.0 3.0 [0.0, 3.0]" (correct)
Symmetry/implied bullets verified as part of 1 (ordering) ; implied-total is plain linear constraint.

## Fix pass
Changes: bound/var_type shown in add_var idiom; symmetry made non-strict (ties allowed; dropped vague "fix the first"); AND stated for binaries, abs "when minimising d"; big-M given as explicit per-disjunct formulas; implied-total example made complete (sum(demand)); tour "i != j, both not 0" clarified. No performance claims were present.
Verify: fix_python_mip_cbc/t.py in podman image python_mip_cbc:v1 (entrypoint python3, from mip import Model, xsum, minimize, BINARY, INTEGER):
alldiff [1.0, 2.0, 3.0, 4.0]; ties [0.0, 2.0, 2.0] (x[i]<=x[i+1] allows ties); tour 10.0 10 (matches brute force); and 1.0; max 7.0; abs 7.0; disj 2.0 5.0 (M1/M2 formulas, correct); implied 8.0.

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `22 [0, 1, 1]`.
