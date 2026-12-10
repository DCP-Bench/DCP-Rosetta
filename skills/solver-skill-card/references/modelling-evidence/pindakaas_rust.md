# Efficient modelling evidence: pindakaas_rust

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Effects: only the One Linear timing is a measured effect (evidence u.rs: 0.016 s vs 0.58 s, domain 0..=3000). Other bullets state what the construct is or definitional counts (pairwise = quadratic clauses; per-value cost of domain = docs.rs IntVar encodings, no internal claim beyond "costs literals", previously accepted in the card).
Verified: scratch_pindakaas_rust/t.rs: Equal 1 Linear over 6 lits, x-y LessEq -1, x+y Equal 7 on 0..=3000, equals reused in add_clause -> output "2 5". Command: podman run --rm --network=none --entrypoint sh -v DIR:/w:Z localhost/dcp-eval/pindakaas_rust:v1 -c 'cd /w && rustc --edition 2021 -O t.rs --extern pindakaas=$(ls /opt/rust/deps/libpindakaas-*.rlib) -L /opt/rust/deps -o t && ./t'
Lookups, symmetry (LessEq 0), implied totals: verified in modelling-evidence/pindakaas_rust.md. Lookups clause shown schematically (idx.equals(j) needs `let` binding with &mut s, as in the card's Modelling section).

## Claims check
Source not in image (only rlibs), so internals claims could not be confirmed from source.
1. "each reification adds a literal and clauses per value" - dropped (internal, unconfirmed). Kept measured timing 0.016 s vs 0.58 s (run, t.rs).
2. "each value costs literals" - rewritten to "fewer values, smaller model" (no encoding claim).
3. "pairwise add_clause = quadratic clauses" - confirmed (user-written n(n-1)/2 clauses, definitional).
4. Reuse of equals literal, lookups, symmetry, implied totals - no internals claimed; verified earlier by runs.

## Earlier evidence (r20 Modelling section, replaced)

# pindakaas_rust sources
Satisfaction-only card: no objective bullet. r19 w0 lead: 15/30 accepted, all optimisation failures are harness, 2 memory failures (cmo_2012, cur_num) with big IntVar domains plus many equals/at_least reifications -> Encoding size bullet.
- Domains: old section + accepted models (94 use IntVar::new). Verified in scratch t.rs (forbid x2=3 -> solution x2=2).
- Structure: all-different per value via Linear LessEq 1, old section; accepted models use Comparator::Equal 203x, LessEq 29x, new_lit 65x. Verified in t.rs (all-different over 5 vars, result [4,5,2,3,1]). Note: equals returns BoolVal, so LinExp needs match BoolVal::Lit(l) (LinExp::from(BoolVal) does not compile).
- Lookups: element and tuple-selector idioms verified in t.rs (r=5 for idx 3 -> row[3]=5; tuple (1,2) chosen: x4=1,y=2). Reifications bound with let first (two &mut s in one expression fail to borrow-check).
- Symmetry/Implied: x0<x1 via Linear LessEq -1 and sum=15 verified in t.rs.
- Encoding size: u.rs, domain 0..=3000, x<y: Linear row 0.016 s vs 3001 equals/at_least reifications 0.58 s. Command: rustc -O --extern pindakaas=/opt/rust/deps/libpindakaas-*.rlib in the image.
Run: podman ... rustc --edition 2021 t.rs --extern pindakaas=... -> "[4, 5, 2, 3, 1] r=5 y=2".

## Fix pass
Changes: (1) Lookups: idx domain must equal the row indices (else r unconstrained for out-of-range idx). (2) Symmetry: strict `LessEq -1` replaced by `LessEq 0` (ties allowed), `-1` only if values differ; dropped unverified "fix the first with Equal". (3) Encoding size: dropped untested "split products on small factor" clause; explicit `x<y`. Trimmed wording to fit length. No performance claim kept beyond construct description (u.rs timings remain in evidence above).
Verify: fix_pindakaas_rust/t.rs (full combined program with LessEq 0) -> "[4, 5, 2, 3, 1] r=5 y=2"; v.rs (x<=y, x+y=6) -> "3 3" (tie accepted). Command: podman run --rm --network=none --entrypoint sh -v DIR:/w:Z localhost/dcp-eval/pindakaas_rust:v1 -c 'cd /w && rustc --edition 2021 -O v.rs --extern pindakaas=$(ls /opt/rust/deps/libpindakaas-*.rlib) -L /opt/rust/deps -o v && ./v'

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `[9, 5, 6, 7, 1, 0, 8, 2]`.
