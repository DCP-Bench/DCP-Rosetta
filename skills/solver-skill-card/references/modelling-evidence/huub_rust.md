# Efficient modelling evidence: huub_rust

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Constructs (unique, cumulative, disjunctive, no_overlap, table, element, linear le, x.eq(v) sums, mul, ne, le chain) all verified earlier (r20 fix_huub_rust/f1.rs, see evidence file); no new construct forms run.
Effect claims: "single constraint with own propagator" = native Model API methods (docs.rs huub 100.1.0 Model); no decomposition in the model. Docs pages could not be parsed offline (rustdoc HTML via curl), no source in image; claims kept descriptive.
Tight domains: only "domain size sets integer encoding" stated; not verified by run (old r19 hypothesis dropped from performance wording).
Dropped: tour recipe, lookups bullet (API-like), "counting per value" kept inside Linear bullet.

## Claims check
Source: huub 100.1.0 crate (crates.io download, src/ in claims_huub_rust/src/huub-100.1.0/src).
1. unique/cumulative/disjunctive/no_overlap "single constraint with own propagators": confirmed (constraints/int_unique.rs to_solver posts IntUniqueBounds by default; cumulative.rs CumulativeTimeTable; disjunctive.rs DisjunctivePropagator (+symmetric copy); int_no_overlap.rs IntNoOverlapSweep). Wording "single" dropped (disjunctive posts two).
2. table "own propagator": REWRITTEN; int_table.rs to_solver adds selector Boolean per row + clauses (no selector for 2 vars), no propagator.
3. element "own propagator": REWRITTEN; int_array_element.rs: constants array -> clauses (IntValArrayElement::to_solver), variables array -> IntArrayElementBounds propagator.
4. linear le = single linear propagator: confirmed (int_linear.rs to_solver: LessEq -> IntLinearLessEqBounds; Equal -> two); eq "two" added. (Pure-Boolean terms are PB-simplified first; not claimed.)
5. "one Boolean per x and v" for x.eq(v) counts: REWRITTEN to "Boolean views" (model/view/integer.rs eq returns BoolView::IntEq; literal creation eager or lazy per encoding).
6. mul/pow/abs "define new views": REWRITTEN as wrong; they post IntMulBounds/IntPowBounds/IntAbsBounds propagators (model/expressions.rs).
7. "domain size sets size of integer encoding": DROPPED (eager vs lazy storage, solver/decision/integer.rs, not verified as a size rule).
8. Symmetry and implied constraint bullets: no internals claims. No idiom form changed (prose only); constructs verified earlier in r20 f1.rs.
Totals: confirmed 3 (1,4 and eq part), rewritten 4 (2,3,5,6), dropped 1 (7).

## Earlier evidence (r20 Modelling section, replaced)

# huub_rust modelling section sources
- Domains: r19 diagnosis: multi timed out with objective domain -big..=big (hypothesis, not verified); table-on-one-var form from old card section (not separately run; same `m.table` form used in accepted models, 11 uses).
- Structure: old section's tour encoding; accepted models (tsp, knights_tour, bus_scheduling) use unique + order + element chain. Verified in scratch_huub_rust/t1.rs (rustc against /opt/rust/libdcp_huub.rlib in the image): n=5 gives "circuits 24 Complete" (= 4!), including the closing element. cumulative/disjunctive/no_overlap/unique usage: card API forms, accepted models use them.
- Counting: t1.rs second part: sum of `x.eq(1)` linear == 2 with table and chain of `le`: "sorted sols 2 Complete" (correct count).
- Lookups: `element` is the most used construct in accepted models (32 uses), `mul` 39 uses.
- Symmetry: `le` chain verified in t1.rs (sorted sols 2).
- Implied: old section. Dropped the old claim that 2-term/coefficient equalities hang: t2/t3 (domains up to 2e9) ran in <1 s either way, so not reproduced.

## Fix pass
Changes: added missing `.post()` to table/counting/element/ne/unique idioms (idioms were incomplete as posted); declared `ord` domain `0..=n-1` and lookup index `i` in `0..=len-1`; removed "avoid one reified comparison per pair" (unevidenced performance-style claim), removed "huge symmetric range" wording; noted `le` allows ties; made Implied bullet a concrete complete form (dropped unrun `bools_sum ... partition` form).
Verified: <r-dir>/r20/fix_huub_rust/f1.rs via `podman run --rm --network=none --entrypoint sh -v $PWD:/w:Z localhost/dcp-eval/huub_rust:v1 /w/run.sh f1.rs`. Output: tour+lookup (18, Complete) [python brute force: 18]; count (2, Complete); disj 12, cumul 12, noov 12 (all match brute force). Combined tour (unique, ne, ord, element chain + closing) with constant-row element and mul define ran in one model. no_overlap needs per-object Vec<View> origins and View sizes (API form, not in section). Not run: the Implied `le` total form is the same `linear().le().post()` pattern as run ones.

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `22 [0, 1, 1] (rustc -D unused_must_use)`.
