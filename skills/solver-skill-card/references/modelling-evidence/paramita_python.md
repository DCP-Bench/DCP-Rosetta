# Efficient modelling evidence: paramita_python

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Effect claims are general SAT/CNF facts (each Bool = one variable; PB/cardinality constraints are translated to clauses by to_cnf); no engine-specific speed claims made.
Bullets 1,3,4,6: verified earlier (evidence file: t1/t2/f1 runs). Bullet 2: t1.py. Bullet 5 (gcd scaling, dropping zero terms): new run scratch_paramita_python/e1.py via
podman run --rm --network=none --entrypoint python3 -v $PWD:/w:Z localhost/dcp-eval/paramita_python:v1 /w/e1.py
-> MAXSAT_ANSWER.OPTIMAL, objective -7 (costs 10,20,40 /10), assignment valid with per-value <=1 and per-item ==1. Implied: old section.

## Claims check
Library logic is in a compiled extension (no readable .py for the encoder); checked by run claims_paramita_python/c.py.
1. "every `sum(w*b) <= k` is encoded into clauses": confirmed. to_cnf(expression, new_aux_fn, encoder: PbToCnfEncoder) on sum of 6 Bools <= 2 returned a CNF-level BinaryOperation and called new_aux_fn 13 times (auxiliary Bools); signature in paramita.modelling.to_cnf.
2. "every Bool is a SAT variable": confirmed (Bool is the atom of the CNF; aux Bools above are also variables).
3. Other bullets (one-hot, bits, order encoding, Iff products, gcd, symmetry, implied) state modelling idioms only, no engine-internals claims; unchanged.
Result: 2 confirmed, 0 rewritten, 0 dropped; section unchanged.

## Earlier evidence (r20 Modelling section, replaced)

# paramita_python sources
- Domains: old card section (one-hot / bits). Verified t1.py (scratch_paramita_python): y one-hot, 3-bit z<=5, `x+z==7` solved (x=3,z=4) via SatSolver Cadical300 -> "solve True". "Overshoot" is general PB semantics (bits can hold up to 2^n-1).
- Structure: accepted tsp model uses arc Bools + order bits `at_least` with `Or([~succ, at_least[j][1]])` base and chained implications; r19 w0: tsp timeout, so strongest form kept. Verified in t1.py: order bits with If chain, `If(go, r1 == r0 + 1)`, rank sums -> ranks (2,3). Exactly-one/at-most-one grid verified in t2.py (valid assignment returned). Failure assignment_costs (missing at-most-one per person) motivates the per-value `<= 1`.
- Lookups: t2.py `Iff(p, And([a0,a1]))` with weighted objective -> OPTIMAL, p False cost 1 (correct min).
- Symmetry: old section; `r0 < r1` on sums verified in t1.py (1,2).
- Implied: old section (totals).
- Encoding size: tsp accepted model drops zero costs (`if cost > 0`); `add_to_weighted_container(-cost, ...)` OPTIMAL cost 5 in t1.py (min correct). gcd scaling is arithmetic, unrun.
Commands: podman run --rm --network=none --entrypoint python3 -v $PWD:/w:Z localhost/dcp-eval/paramita_python:v1 /w/t1.py

## Fix pass
- Ran <r-dir>/r20/fix_paramita_python/f1.py (4-node tour combining arc Bools, order bits k=1..n-1 with If chain, r[start]==0, If(go,r[j]==r[i]+1), r[1]<=r[2], Iff(p,And), gcd-scaled weights, MaxSAT): `podman run --rm --network=none --entrypoint python3 -v $PWD:/w:Z localhost/dcp-eval/paramita_python:v1 /w/f1.py` -> OPTIMAL, tour (0,1),(1,2),(2,3),(3,0), ranks [0,1,2,3] (correct under r1<=r2).
- Changes: order bits now state range k = 1..n-1, rank = sum(ge[i][1:]), and r[start]==0 (base case, previously implicit); symmetry uses `<=` (ties allowed) instead of strict `<`. No performance claims present.

## Levels-v2 with-skill study (2026-12-09)

Three with-skill models over-restricted in the direction the card's levers point, where
their no-skill counterparts did not:
- `sum(y) == 1` one-hot applied to a charge level that exists only when the charger is
  visited, made every instance with two or more chargers unsat (t-113cdbb2);
- "create Bools only for combinations that can occur" and "order interchangeable objects"
  applied to batch slots already ordered in time put the lowest-index job in the first
  batch (t-307050c0, up to +63% cost);
- per-train time windows cut to keep the encoding small dropped feasible schedules
  (t-f4e430e1).
The card now says a one-hot for an optional choice sums to its use literal, that only
combinations no feasible solution uses may be omitted, with enough bits for the range,
and that symmetry breaking applies only to objects identical in data and role.

### Integers and long horizons (2026-12-09)

paramita_python:v1 has no integer type (`paramita.modelling` exports `Bool` and expression
classes; `paramita.encoders` only `PbToCnfEncoder`), so every integer is hand-built. Levels-v2
with-skill models slipped in hand-encoded integers: t-8a9d15c6 had a sign error in a charge
function, and t-113cdbb2 put `sum(y) == 1` on an optional choice. The API row now says how to
build an integer once as an expression (one-hot or offset bits) and reuse it. Checked:
`x = 3 + sum(2**q * b[q])`, `y = sum(2**q * c[q])` with `x + 5 <= y`, `y - x >= 9`, `x >= 6`,
CaDiCaL 3.0.0, gives SAT with x = 6, y = 16. The Domains bullet sends long ranges to bits with
a window per variable. "Weights over their gcd" was dropped from the objective bullet: it
changes the reported cost unless the result is rescaled.

2026-12-09: the example now builds the model in a function (C++: constructor) from its data, then solves and prints. Run in its dcp-eval image: `22 [False, True, True]`.
