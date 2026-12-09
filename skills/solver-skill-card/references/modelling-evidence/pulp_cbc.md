# Efficient modelling evidence: pulp_cbc

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Effect claims: standard MIP theory (CBC is LP-based branch and cut: COIN-OR CBC docs https://github.com/coin-or/Cbc; PuLP docs https://coin-or.github.io/pulp/). Big-M weakens LP relaxation; disaggregated links y<=z are tighter than aggregated sum<=n*z; max/abs one-sided forms are linear LP rows.
Verified earlier (evidence file): bounds/assign, disjunction, symmetry, max/abs/AND.
New construct verified: scratch_pulp_cbc/t.py (disaggregated y[i][j] <= z[j] plus capacity link), run with
podman run --rm --network=none --entrypoint python3 -v $PWD:/w:Z localhost/dcp-eval/pulp_cbc:v1 /w/t.py -> Optimal 11.0

## Claims check
1. CBC is LP-based branch and cut, prunes with LP relaxation: confirmed (COIN-OR Cbc README; run log claims_pulp_cbc/t.py shows Cbc feasibility pump, branch and bound, LP-based search).
2. Big-M weakens the LP relaxation / disaggregated links give stronger bound: confirmed (standard MIP theory; no engine-internal claim).
3. "give CBC a direct LP" (linear 0/1): rewritten to "are plain linear rows" (describes construct only).
4. One-sided max/abs rows, no binaries: confirmed by run (model t.py, Optimal 3.0, all idioms combined).
5. Symmetry x[i]<=x[i+1] cuts equivalent branches: confirmed (generic MIP; ran in t.py).
6. Size/implied totals bullet: no internals claim.
Totals: confirmed 5, rewritten 1, dropped 0.

## Earlier evidence (r20 Modelling section, replaced)

Verification: <r-dir>/r20/scratch_pulp_cbc/t.py, run with
`podman run --rm --network=none --entrypoint python3 -v $PWD:/w:Z localhost/dcp-eval/pulp_cbc:v1 /w/t.py`
Output lines: assign Optimal 7.0 [1,2,3,0]; tsp Optimal 21.0 (equals brute-force optimum); misc Optimal z=1 pr=5 mx=5 dd=2; sym Optimal [0,1,2]; disj Optimal 5.0.

1 Domains/bounds: r19 w0 slow class from loose bounds/big-M (jobshop, broken_weights); old section. Verified: assign.
2 Structure: old section; r19 slow position-grid models (knights_tour, calvin, magic_hexagon). Verified: tsp (arcs, out/in, order vars with big-M give the true optimum).
3 Lookups: old section; r19 graceful (one-sided abs), big_bang2/broken_weights/cmo (poor product linearisations); accepted models use lpSum of weighted binaries. Verified: assign (weighted cost), misc (AND, binary*int, max, abs under minimisation).
4 Disjunctions: accepted jobshop model uses this form; r19 jobshop timeout came from M = sum of durations vs a greedy-schedule M. Verified: disj.
5 Symmetry: old section. Verified: sym.
6 Implied constraints/size: old section; r19 csplib_003 (m^4 weak rows), 033, 012. Plain constraints and lpSum over filtered lists, covered by the other runs; no separate run.
Omitted per brief: runner-specific advice (bounded objective variable, 1-based ids).

## Fix pass
Changes: Structure tour made complete (o[0]==0, order bounds [0,n-1], order constraint only for arcs with j != 0, M = n-1 explicit; the old text without the j != 0 exclusion would be infeasible on the return arc). Lookups: product needs 0 <= u <= U stated; max/abs marked "when minimising" (one-sided forms). Disjunctions: b declared binary. Symmetry: ties allowed with <=, strict only for distinct values (strict -1 with equal values is infeasible). No performance claims present.
Verification: scratch fix_pulp_cbc/t2.py, `podman run --rm --network=none --entrypoint python3 -v $PWD:/w:Z localhost/dcp-eval/pulp_cbc:v1 /w/t2.py`
Output: tour Optimal 21.0 21 (brute force); ties Optimal [4.0, 4.0, 4.0] 4.0 4.0 (tie-allowing symmetry, max, product).

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `22 [0, 1, 1]`.
