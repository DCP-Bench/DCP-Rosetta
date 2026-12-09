# Efficient modelling evidence: exact

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Source (read in localhost/dcp-eval/exact:v1, /usr/local/lib/python3.12/site-packages/interface/):
- Linear: Exact is a PB solver with native constraints (propagation/, constraints/ dirs; addConstraint -> IntProg constraint). Self-evident from the interface; no specific speed number claimed.
- Encoding: Exact.cpp addVariable(name, lb, ub, encoding="log"); allowed "order","log","onehot". IntProg.cpp addVar: LOG = log2(range) bits, ORDER/ONEHOT = range (+1 for onehot) variables.
- Products: IntProg.cpp addMultiplication expands factors' encoding bits into product terms, one aux var per distinct bit-product (multAuxs) with clauses, then a linear constraint for z. Term count = product of factor bit/value counts.
- Reification: IntProg.cpp addReification = Right+Left implications; addRightReification / addLeftReification = one direction.
- Symmetry, implied, split-product: verified constructs from evidence file (unchanged).
Run (new constructs: encoding strings, product with log x onehot factors, right reification, order var):
podman run --rm --network=none --entrypoint python3 -v scratch_exact/e:/w:Z localhost/dcp-eval/exact:v1 /w/t.py
Output: `17 [9, 3, 5, 27, 1]` and brute force `(17,)`.

## Claims check
(source: /usr/local/lib/python3.12/site-packages/interface/IntProg.cpp in localhost/dcp-eval/exact:v1)
- Linear "one native constraint": IntProg::addConstraint (l.312) calls solver.addConstraint once per bound (lower, upper). Rewritten to "one pseudo-Boolean constraint (per bound)" -- confirmed.
- Encoding log ~log2 bits; order/onehot one per value: addVar l.87-89 (msb(range)+1 vs range, +1 for onehot) -- confirmed.
- Products one auxiliary per product of encoding bits: addMultiplication l.386-470, multAuxs map, aux per distinct bit-product -- confirmed.
- Reification "one implication": addRightReification l.351 adds an implication per bound (two for an equality) -- rewritten to "one direction"; addReification l.329 adds both directions -- confirmed.
- "Solver cannot infer" (implied constraints): unverifiable -- rewritten to "redundant totals".
- Symmetry, order encoding of small domains advice: no internals claims.
Counts: confirmed 3, rewritten 3 (one overlaps with confirmed), dropped 0. No code changed, no rerun needed.
Recheck: all claims re-verified against IntProg.cpp (addVar l.87-89, addConstraint l.312-326, addReification/addRightReification). Trimmed "tightly" to meet the 1150 limit (was 1154); no construct changed.

## Earlier evidence (r20 Modelling section, replaced)

Evidence: old section (83dcfc909) kept and extended; r19 exact_w0: cmo_2012 and csplib_005 timed out on addMultiplication-heavy models (products, self-products), tsp used MTZ order vars (kept as the tour bullet). Accepted models use addConstraint (720x), addReification (10x), addMultiplication (15x).
Verification (scratch_exact/t.py, run in localhost/dcp-eval/exact:v1 with python3):
- Domains/one-hot + all-different (T1): maximise sum of 3 all-different vars in 1..4 -> 9, [2,4,3].
- Tour (T2): 4-node cycle with o0=0, reified arcs skip j=start -> 5, valid cycle 0-3-2-1-0.
- Lookups x==v via order encoding (T4): x=2 gives h1=h2=1, h3=h4=0, e=h2-h3=1.
- Products by splitting (T3): b fixed 2, maximise z-a, a<=5 -> 5 (z=10).
- Symmetry: same addConstraint form as T1 (lb True, ub False).
- abs (T5): a=3,b=8 minimise d -> 5.

## Fix pass
Changes: bounds now cover z/order/index vars and one-hot linking is explicit; Lookups x==v: bounded x, h_v for v=1..m+1 (h_{v+1} defined at the top value); Products: z bounded, b linked to one-hot yb_v; Symmetry: strict `lb 1` replaced by ties allowed (`lb 0`), vague "fix the first" dropped; Implied: vague "count bounds on prefixes" replaced by a concrete total constraint. No performance claims were present ("addMultiplication only for large domains" kept as a construct choice from r19 timeouts).
Verification: `podman run --rm --network=none --entrypoint python3 -v fix_exact:/w:Z localhost/dcp-eval/exact:v1 /w/f.py` (fix_exact/f.py combines one-hot all-different, table cost, order-encoded x==v indicator, split product in one model) -> `comb -6 [4,3,2,0,3,12]`, brute force `-6`; `sym 2 [2,2,2]` (ties feasible with lb 0); `imp 9` (total >= 7 handled). Tour idiom previously verified (T2).

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `22 [0, 1, 1]`.
