# Efficient modelling evidence: essence_prime_minion

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Run: scratch_essence_prime_minion/a.eprime in image (java -jar /opt/savilerow/savilerow.jar a.eprime -out-minion a.minion -run-solver -minion-bin /opt/savilerow/bin/minion). Result p=[1,3,4,2], tot 26, 23 nodes. Minion output constraint counts: gacalldiff 1, table 1, watchelement 8, weightedsumleq/geq 3 each, sumleq/geq.
- Globals: allDiff->gacalldiff, table->table seen in a.minion. gcc: construct only (verified earlier, evidence file); no effect claim.
- Linear sums: weightedsum* seen in a.minion. Auxiliary variables for nonlinear *,/,%: general Savile Row knowledge, no run here (mild claim).
- Tight domains: general; no performance claim beyond smaller domains.
- Lookups: watchelement seen in a.minion.
- Symmetry, implied, search: constructs ran (a.eprime; evidence file); no effect claims. Note: branching/heuristic before minimising (minimising first = parse error, reproduced).

## Claims check
Run: claims_essence_prime_minion/c.eprime (Savile Row -> c.minion, constraint counts via grep).
- allDiff -> gacalldiff: confirmed (c.minion gacalldiff([x_1..x_4])).
- table -> table: confirmed (earlier a.minion).
- sum w*toInt(b) -> weightedsumleq/geq: confirmed (c.minion weightedsumleq/weightedsumgeq).
- *,/,% need auxiliary variables: WRONG; c.minion has native product, div_undefzero, modulo_undefzero without aux vars. Rewritten to name product/div/modulo constraints.
- Tight domains -> smaller Minion domains: confirmed (DISCRETE x {1..4}, t {2..10} in c.minion). Reworded.
- cost[i,s[i]] -> watchelement: confirmed (a.minion, 8 watchelement).
- gcc: no internals claim (c.minion shows gccweak; not stated).
- Symmetry/implied/search: no engine claims (lexleq seen in c.minion).
- Removed phrase "chain of \/" (advice only, space).

## Earlier evidence (r20 Modelling section, replaced)

# essence_prime_minion sources
- Domains: r19 w0 diagnosis (card only); accepted models use bounded finds and `table` (5 of generated models). Verified: t1.eprime ran (c in int(0..2), table([c[1],c[2]],...)).
- Structure: tsp/mario accepted models use permutation/position encodings (Essence' has no circuit); allDiff in 55 accepted models, gcc 1, table 5. Verified t2.eprime: allDiff(p), p[(i % n)+1] tour cost, gcc(c,[0,1],cnt), table -> "letting p be [1,3,4,2]  total 21".
- Lookups: cost[i, s[i]] verified in t3.eprime -> "z be 7"; toInt in 58 accepted models.
- Symmetry: p[1]=1, <=lex on g rows, c[i]<=c[i+1]: all ran in t2.eprime (solution found, 25 nodes).
- Implied: parentheses needed, found by error "Identifier `i' is already defined" when unparenthesised; parenthesised form ran in t2.
- Search: branching used in 68 accepted models, heuristic in 4. Verified order: branching/heuristic before minimising works; "minimising" then "branching" gives parse error. All via `java -jar savilerow.jar f.eprime -run-solver -minion-bin /opt/savilerow/bin/minion` in the image.
- Dropped: the r19 size-field (`given`/_dimK) advice is runner/API, not modelling.

## Fix pass
- Ran combined model fix_essence_prime_minion/a.eprime (and b.eprime with `heuristic conflict`) in the image: `java -jar savilerow.jar f.eprime -run-solver -minion-bin /opt/savilerow/bin/minion`; combines allDiff, p[1]=1, tour cost, toInt, cost[i,s[i]], <=lex, c[i]<=c[i+1], gcc with constant counts, table, parenthesised sums, branching+heuristic+minimising. Output: p=[1,3,4,2], total 21, s=[2,1,3], z 7 (hand-checked correct), both heuristics identical.
- Changed: Lookups bullet now states the index variable's domain must lie within the matrix range (declared `int(1..m)`); shortened wording elsewhere to fit 1100 chars. No performance claims were present.
