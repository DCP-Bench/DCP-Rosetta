# Efficient modelling evidence: hermax

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Sources (image localhost/dcp-eval/hermax:v1, site-packages/hermax/model):
- Tight domains: core.py `int` docstring "ladder-encoded bounded integer"; clause counts 1154 vs 66542 from old evidence t3.py (`m.to_cnf()`). mk bound: ordinary int.
- Booleans: bool_matrix/exactly_one in old verified section; obj terms -> soft clauses (core.py solve: `m._soft`, MaxSAT backend when soft present); wide int objective uses binary bits (_integer_objective.py `_uses_binary_objective`) - not claimed in text.
- Globals: all_different docstring (variables.py: auto chooses pairwise vs bipartite); table docstring (encoder chosen from size, large tables row selectors); cumulative docstring (backend time/task chosen from domains/horizon).
- Conditional: only_if verified in old evidence f1.py; "no big-M" = it is a Boolean-enforced constraint, no multiplication exists (constant coefficients only).
- Symmetry: increasing docstring "x[i] <= x[i+1]"; verified earlier.
Verification: podman run --rm --network=none --entrypoint python3 -v scratch_hermax:/w:Z localhost/dcp-eval/hermax:v1 /w/e1.py (all_different+increasing, cumulative backend="time", bool exactly_one, table, mk>=s+d, weighted obj) -> `True 5 [0, 1, 2, 3] [False, False, True]`.

## Claims check
(source: /usr/local/lib/python3.12/site-packages/hermax/model in image)
1. int ladder-encoded, clauses grow with range: confirmed (core.py:1591 docstring; 1154 vs 66542 clauses run).
2. Booleans give weighted soft clauses: confirmed (core.py _soft/apply_soft_weights; earlier run with weighted obj).
3. all_different encoding picked from sizes: confirmed (variables.py:1995-2000 auto -> _prefer_bipartite; _all_different.py clause_costs).
4. table encoder from size: confirmed (core.py:2190 docstring).
5. cumulative backend from domains/horizon: confirmed (core.py ~2086 docstring, backend auto/time/task).
6. only_if enforces only when b, no big-M: confirmed (expressions.py:251-257 adds negated gate literal to each clause).
7. increasing = x[i]<=x[i+1]: confirmed (variables.py:2011).
8. "Native globals" wording: rewritten to "Built-in globals" (no internals claim).
9. Implied constraints / one literal per option: no internals claim; kept.

## Earlier evidence (r20 Modelling section, replaced)

# hermax section sources
Image: localhost/dcp-eval/hermax:v1, run via `podman run --rm --network=none --entrypoint python3 -v scratch_hermax:/w:Z ... /w/tN.py`.
- Domains: old section; t3.py: 6 all_different ints, ub 20 -> 1154 clauses, ub 2000 -> 66542 (`m.to_cnf()`). Few values: old section.
- Structure: tour verified in t1.py (5 nodes, `tour True 26`, valid permutation matrix, u[0]==0, order only for j != 0 = base case). `m.vector([...]).all_different()` appears ~15x in accepted models (generated_models/*/hermax). Old section's tour bullet kept.
- Scheduling: t2.py disjunctive 3 tasks -> makespan 9 (correct), cumulative cap 2 -> 5 (correct). `mk >= s+p` form because `m.max` rejects linear expressions (TypeError seen). cumulative used in 2 accepted models.
- Lookups: t1.py `c == sum(cs[k]*(a[0]==k))` and `m.table([a[3], t], allowed=...)` both solved correctly (`misc True`). 30 accepted models use `m.table`.
- Symmetry: `increasing()` verified in t1.py (strict, result [0,1,2,3]); old section.
- Implied/size: old section. r19 hermax_w0 failures (1-based ids, missing exclusion) are conventions, left out; tsp/pythagorean timeouts motivate the size/tour bullets.

## Fix pass
Faults fixed: tour used `u` undeclared (added `u = m.int_vector("u", n, 0, n-1)`); constraints lacked `m &=`; lookup index `x` unbounded (now `m.int(.., 0, K-1)`, `range(K)`); `m.int` for makespan given bounds; symmetry bullet showed no declaration, and `increasing()` is non-strict per its docstring ("x[i] <= x[i+1]", ties allowed) -- stated; dropped unevidenced claim "avoid a position-by-item grid".
Verified: fix_hermax/f1.py combines all bullets (tour, cumulative, disjunction, makespan, lookup+table, bool_vector exactly_one, increasing, vector all_different, sum implied) in one Model.
Command: `podman run --rm --network=none --entrypoint python3 -v fix_hermax:/w:Z localhost/dcp-eval/hermax:v1 /w/f1.py`
Output: `True 26 5 1 [0, 3, 1] [2, 2, 4] [True, False, False, False]` (section trimmed to fit 1100 chars after the edit; tour cost 26, makespan 5, lookup cost 1, ties allowed in q).

## Levels-v2 with-skill study (2026-12-09)

A with-skill model (trial t-6c88f94c, train-station scheduling) copied the card's bare
`(s[i] + p[i] <= s[j]).only_if(b)` and posted none of its conditional constraints: the
makespan bound and every optional non-overlap were missing, so it reported objectives
below the true optimum. Its no-skill counterpart wrote `m &= (...).only_if(...)`. The card
now shows `m &=` on every constraint idiom and says a bare call posts nothing.

### Long horizons (2026-12-09)

hermax:v1 (`Model.int` docstring: "Create a ladder-encoded bounded integer variable"; no other
integer encoding on `Model`). Ten `m.int_vector("s", 10, 0, H)` starts chained by
`m &= s[i] + 5 <= s[i + 1]`, `to_cnf()`: H = 100 gives 1,000 variables and 1,863 clauses,
H = 1,000 gives 10,000 and 18,963, H = 10,000 gives 100,000 and 189,963, so one literal per
value. Levels-v2 hermax models over a day in seconds were killed for memory in both arms. The
Tight domains bullet now states the size and asks for a window per variable from the data. It
warns against a coarser time unit: Paramita t-f4e430e1 cut the grid and became wrong.
