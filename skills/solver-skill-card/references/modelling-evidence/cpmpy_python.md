# Efficient modelling evidence: cpmpy_python

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

## Claims check
Source: cpmpy 1.1.1 in localhost/dcp-eval/cpmpy_python:v1, cpmpy/solvers/ortools.py; combined run in claims_cpmpy_python/t.py (Circuit, InDomain, NoOverlap, Cumulative, AllDifferent, Increasing, LexLessEq, linear 0/1 -> solved, obj 4).
1. Globals "each become one CP-SAT constraint": rewritten to "posted as one native CP-SAT call" (ortools.py: AddAllDifferent l.612, AddAllowedAssignments l.618, AddAutomaton l.627, AddCumulative l.646, AddNoOverlap l.684, AddCircuit l.736, AddInverse l.740). Caveats not stated: Circuit also creates n^2 arc booleans (l.722-736); NoOverlap is posted as Cumulative if a duration may be 0 (l.683).
2. "feed CP-SAT's LP bound": rewritten to "linear constraints, which CP-SAT's LP relaxation uses" (confirmed: ortools sat_parameters linearization_level doc: level 1 adds the linear constraints to the LP relaxation).
3. "x*y, //, %, abs add auxiliary variables with weak bounds": rewritten, weak-bounds part dropped (unconfirmed); aux variable + AddMultiplicationEquality/AddDivisionEquality/AddModuloEquality/AddAbsEquality confirmed l.567-588.
4. "totals CP-SAT cannot infer": rewritten to "redundant totals" (inability not confirmed).
5. Tight domains, Symmetry bullets: no internals claim (Increasing/LexLessEq/InDomain are not in supported_global_constraints l.88, so decomposed; not stated).
Counts: confirmed 2 (globals native calls, LP), rewritten 3 (incl. confirmed-part retained), dropped 0.

## Earlier evidence (r20 Modelling section, replaced)

# cpmpy_python sources
Evidence: r19 w0_B run accepted 28/29 (only session2_maximal_independent_sets invalid; no per-solver lead file). Accepted models use AllDifferent (91/164), intvar, sum; Table/Regular/Circuit/Cumulative/InDomain/Inverse rarely (<=5 each), so structure bullet names them. Old card section kept: Domains, Structure (Circuit), Lookups, Symmetry, Implied.
Verification (podman, image dcp-eval/cpmpy_python:v1, cpmpy 1.1.1, scratch t.py/t2.py, all printed True with sensible values):
- Domains: InDomain(x,[1,4,7]) with x>2 -> x=4; objective/end vars with bounds ran in Cumulative test (max(en) minimised -> [5 3 7]).
- Structure: Circuit(succ) + InDomain successor domains -> [1 2 3 0]; cost sum of cpm_array(d[i])[succ[i]] minimised -> [2 0 3 1], 21. AllDifferent(q+np.arange(n)) and q-np.arange(n) -> 6-queens [2 5 1 4 0 3]. Table -> [3 4]; Regular(z,tr,0,[0,1]) -> [1 0 1 0 0]; Cumulative(st,dur,end,demand,cap) (positional) ok; GlobalCardinalityCount ok; Inverse -> [2 1 0 3].
- Lookups: cpm_array(2D)[i,j]==4 -> i=1,j=1.
- Symmetry: IncreasingStrict(w) -> [0 1 2 3]; LexLessEq rows -> True.
- Implied: cp.sum(boolvars)==2 and row/col sums on boolvar matrix -> True.
- Linearity: cp.sum(w*x) is standard (card example); no solver run needed beyond knapsack in card.
No Search bullet: model does not control search.

## Fix pass
Changes: succ declared `cp.intvar(0, n-1, shape=n)` (Circuit idiom complete); lookup index vars bounded `cp.intvar(0, n-1)`; diagonals now both `q + arange` and `q - arange`; symmetry `IncreasingStrict` -> `Increasing` (ties allowed); dropped nothing else; "avoid reified boolean" kept as construct-instead-of wording (no speed claim); trimmed wording to fit limit.
Verify: fix_cpmpy_python/t.py in dcp-eval/cpmpy_python:v1 (podman --entrypoint python3): tour -> [2 0 3 1] cost 21; D[i,j]==15 -> i=2,j=0; 6-queens with both diagonals -> [2 5 1 4 0 3]; Increasing(w), sum==4 over 4 vars domain 0..2 -> [1 1 1 1] True, while IncreasingStrict same -> False (so strict was wrong with ties); Cumulative min makespan [0 0 2] 4; InDomain -> 4.

2026-12-09: the example now builds the model in a function (C++: constructor) from its data, then solves and prints. Run in its dcp-eval image: `22 [False  True  True]`.
