# Efficient modelling evidence: scip_python

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Claims: LP bound/nonlinear spatial branching, big-M looseness, handler propagation = general SCIP knowledge (SCIP docs: constraint handlers, nonlinear handler; scip.zib.de). Indicator/cumulative/and/or/xor/SOS1 constructs verified.
Run: podman run --rm --network=none --entrypoint python3 -v scratch_scip_python:/w:Z localhost/dcp-eval/scip_python:v1 /w/t.py -> "optimal 4.0 [0.0, 0.0, 2.0] 0.0 1.0" (cumulative, mk objective, AND, indicator, SOS1, abs, x*y combined). addConsOr/Xor verified earlier in evidence file.

## Claims check
Run: claims_scip_python/t2.py (cumulative, and, or, SOS1, indicator, abs, x*y, mk objective) with printStatistics; out.txt.
1. cumulative/and/or/SOS1/indicator each own handler: confirmed (out.txt "Constraints"/presolve tables list or, and, cumulative, indicator, SOS1 handlers). Rewritten to drop "own propagation" wording -> "own constraint handler".
2. "feed the LP bound": rewritten to "use SCIP's linear constraint handler" (linear handler row confirmed in out.txt).
3. "nonlinear and need spatial branching": rewritten; confirmed only that abs/prod expression handlers exist (out.txt "Expressions" table: abs, prod, sum); spatial branching not demonstrated -> dropped.
4. "infinite bounds weaken the LP": rewritten to big-M looseness only (arithmetic, no engine claim).

## Earlier evidence (r20 Modelling section, replaced)

# scip_python sources
- Domains: old section; card API note (default ub infinite). Not separately run (one-hot is plain addCons).
- Structure: accepted models use addConsCumulative (4 files; grep of generated_models/*/scip_python); verified in image (pyscipopt 6.3.0): cumulative on 3 tasks -> "cum optimal 4 [0,0,2]". Tour with indicator order vars on 4 nodes -> "tour optimal 15" (correct optimum 0-1-2-3-0). Old section's tour idiom kept, base case o[start]==0 added.
- Lookups: addConsAnd/abs run: "and/abs 1 3". addConsIndicator used 80x in accepted models.
- Objective: r19 diagnosis (multi timeout, csplib_005 expression objectives; cross-solver lesson bounded objective variable). Verified via makespan variable in cumulative test.
- Symmetry/Implied: old section, kept (no run needed, plain linear constraints).
Command: podman run --rm --network=none --entrypoint python3 -v scratch:/w:Z localhost/dcp-eval/scip_python:v1 /w/t.py

## Fix pass
Changes: tour idiom completed (go[i,j] named, o[i] bounded [0,n-1]); abs requires bounded d; binary*integer replaced by explicit linearisation (old addConsIndicator wording was vague/incomplete); symmetry ordering now non-strict (ties allowed) with "+1" only when values must differ; "fix the first" dropped (vague); bounds note extended to order/big-M vars. No performance claims present.
Verified: podman run --rm --network=none --entrypoint python3 -v fix_scip_python:/w:Z localhost/dcp-eval/scip_python:v1 /w/t.py -> "alldiff [1,2,3]", "cum 4.0", "tour 5.0" (optimum 0-1-2-3-0), "and/or/abs 0.0 1.0 3.0 ..."; /w/t2.py linearisation -> "0 0.0", "1 3.0".

2026-12-09: the example now builds the model in a function (C++: constructor) from its data, then solves and prints. Run in its dcp-eval image: `22 [0, 1, 1]`.
