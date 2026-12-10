# Efficient modelling evidence: pysat

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Constructs all taken from verified evidence (modelling-evidence/pysat.md; t1, t3, t5, t7, fix_pysat/f1.py); none changed in form.
- Booleans/Tight domains/Encoding: clause counts measured in t5.py: direct 1045788, order 767376, coupled 770079 (3 Integers 0..300, two add_linear). "about 25% fewer" = 1-767376/1045788=26%, 1-770079/1045788=26%.
- Counting: seqcounter/PBEnc ran in t4.py, t7.py; auxiliary counter vars are standard seqcounter (Sinz) encoding, pysat.card docs.
- Objective: t1.py threshold softs, t3.py RC2Stratified; f1.py combined run output "7 [3,3,3,3] [1,1,1,1] 4 [1,3]".
- Symmetry: f1.py `>= 0`; effect claim = describes what the constraint is (ordering clauses).
- Implied: t7.py. No effect claim.

## Claims check
Source: pysat/integer.py in localhost/dcp-eval/pysat:v1 (copy in claims_pysat/integer.py); runs claims_pysat/t.py, t2.py.
- Integer 0..1 vs literal: confirmed (Integer.__init__ registers eq vars per value; domain_clauses adds exactly-one via CardEnc; run printed [[1,2],[-1,-2]]); rewritten to say two variables plus clauses.
- Clauses grow with domain size: confirmed by t2.py (10^5-10^6 for three 0..300 with a sum); "~10^6" rewritten as 10^5-10^6.
- "order/coupled about 25% fewer clauses than direct": NOT reproduced (t2.py: order has more clauses for sum<=, diff; fewer for sum==, 2coef). Rewritten: counts differ by encoding and constraint, measure with clausify().
- coupled needed for equals+ge+alldifferent: confirmed (integer.py asserts at equals ~L367 direct/coupled, ge ~L383 order/coupled, add_alldifferent ~L1756 direct/coupled).
- CardEnc seqcounter counter clauses: confirmed by run (5 lits, pool.top 17 => auxiliary vars); rewritten to "auxiliary counter variables and clauses". PBEnc.leq: no internals claim.
- Objective softs/RC2Stratified, Symmetry, Implied: describe constructs only; combined run t.py gave "7 [0,1,3] 4" style correct output (cost 4, x sorted, z=sum).

## Earlier evidence (r20 Modelling section, replaced)

# pysat sources (verification: podman run --rm --network=none --entrypoint python3 -v scratch/w:/w:Z localhost/dcp-eval/pysat:v1 /w/tN.py)
- Domains: r19 contracting_costs OOM with order encoding on 0..5300 sums. t5.py: three Integers 0..300 with two add_linear -> direct 1045788 / order 767376 / coupled 770079 clauses. Accepted models use coupled 48x, order 16x. Booleans as literals: old section, accepted models. Coupled supports equals+ge+alldifferent (card API; t1.py ran coupled x with alldifferent + equals, coupled y equals; order tot with ge).
- Objective: r19 w0 diagnosis, 9/14 failures = objective not encoded as soft clauses. Accepted: 104 RC2Stratified uses, thresholds `cost.ge(v)` (facility_location, jobshop, diet...). t1.py: `for v in 1..16: w.append([-tot.ge(v)],weight=1)` with `sum(x)-tot==0` -> "cost 6 [0,1,2,3] 6 5" (min total 0+1+2+3=6, correct). t3.py: RC2/RC2Stratified agree on weighted soft literals (cost 3, model [1,-2]).
- Structure: alldifferent 69x, CardEnc.equals 53x, seqcounter 78x, PBEnc ~48x in accepted models; t1.py alldifferent ran; t4.py PB encodings differ little (816-1200 clauses), so no encoding-choice advice; unit weights PBEnc 254 vs CardEnc seqcounter 270 (no real difference, so that clause only says to prefer CardEnc for plainness; acceptable but could be dropped).
- Lookups: t1.py element `[-x[0].equals(k), y.equals(t[k])]` gave y=5 for x0=0 (t[0]=5). Correct.
- Symmetry: t1.py `add_linear(x[i+1]-x[i]>=1)` with alldifferent -> [0,1,2,3]. Constant right-hand side also accepted (t5.py "const rhs ok"), so the card's "not a constant" note is overly strict.

- Implied: t7.py 3 row `CardEnc.equals` bounds plus aggregate `CardEnc.equals(lits=all cells, bound=3)` -> Solver.solve() True. Bounds guard bullet dropped per coordinator (t2/t6 findings no longer used).

## Fix pass
- Ran fix_pysat/f1.py (podman run --rm --network=none --entrypoint python3 -v fix_pysat:/w:Z localhost/dcp-eval/pysat:v1 /w/f1.py): combines coupled Integers, `>= 0` ordering, bounded lookup, order-encoded sum z, threshold softs, pool.id Booleans with weighted softs, CardEnc.equals (twice, implied), RC2Stratified. Output "7 [3, 3, 3, 3] [1, 1, 1, 1] 4 [1, 3]" = correct optimum (4 + 3).
- Changes: Symmetry `>= 1` -> `>= 0` (strict order wrongly forbids ties; `>= 1` only when items must differ, as with alldifferent); Lookups: index bounded to `0..len(t)-1` (unbounded index leaves y unconstrained out of range). No performance claims beyond the measured clause counts (t5.py), kept. Other idioms ran unchanged.

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `22 [0, 1, 1]`.
