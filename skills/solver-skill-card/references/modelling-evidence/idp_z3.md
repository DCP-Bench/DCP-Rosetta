# Efficient modelling evidence: idp_z3

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

# idp_z3 notes
Verified in one combined model (scratch_idp_z3/a.idp: typed Pos/Val, inverse y(x(q))=q, x((q+1)%n()), l(i)=<l(j) symmetry, product split l(i)=k => c(i)=k*p(i), count #{...}=2, sum{{ (p(i)*1) | ... }}) via
podman run --rm --network=none --entrypoint idp-engine -v $PWD:/w:Z localhost/dcp-eval/idp_z3:v1 /w/a.idp -> "Model 1" with all constraints satisfied.
Earlier evidence (modelling-evidence/idp_z3.md): successor existential and offset disjunction (t6.idp), typed codomain vs WDF error with plain Int.
Effect claims (not benchmarked; descriptive of grounding): idp-z3 expands quantifiers over finite type interpretations (https://docs.idp-z3.be/); counting/inverse/product-split/lookup/implied claims are descriptions of the construct (one sum, one application, linear term per k, extra constraint), and no speed numbers are asserted. Inverse gain was measured modest (0.08 vs 0.09 s, n=12), so only "replaces pairwise" is claimed.

## Claims check
- Quantifier grounding multiplies instances by type size (bullets Grounding size, Lookups): confirmed, idp_engine/Interpret.py _interpret_aquantification (~l.704-745): "expand the formula by the cross-product of the supersets" via product(*self.supersets).
- Counting = one sum per t: confirmed, aggregates go through same expansion (_interpret_aaggregate l.750, cardinality as if-then-else sum, _add_filter l.~690).
- Product split leaves linear terms: confirmed by same expansion (k substituted as numeral per instance, p(t) stays symbol); run in a.idp earlier.
- Typed domains finite range / inverse replaces pairwise / symmetry: describe construct only, no internals.
- Implied: "prune" was an unverified effect claim; rewritten to "adds a constraint implied by the rest".
Totals: 3 confirmed, 1 rewritten, 0 dropped.
Re-check: Interpret.py l.731-734 "expand the formula by the cross-product of the supersets" / product(*self.supersets) and _interpret_aaggregate l.750 re-confirmed in image. Trimmed symmetry bullet's "(`<` ...)" aside to meet <=1150 chars (was 1162).

## Earlier evidence (r20 Modelling section, replaced)

# idp_z3 sources
- Domains: r19 lead (killer_sudoku type sizing, cmo_2012/tsp unbounded products); old section "bound every integer symbol". Verified: /scratch_idp_z3/t2.idp, t3.idp (`x: Pos -> Val`, model_expand returns Model 1). Plain `x: Pos -> Int` with `0 =< x(p) =< 4` plus `pos(x(p))` raised a domain (WDF) error, so the typed codomain is also the safe form.
- Structure: accepted models use `#{ i in Person: x(i, j) } = 1` (many). Inverse form verified t2/t3/t4 (`y(x(p)) = p`, n=12 runs 0.08 s; pairwise alternative 0.09 s, so gain is modest, framed as alternative).
- Lookups: r19 csplib_005_autocorrelation timed out with filtered double quantifier; index form ran in time. Verified t2/t3 (`x((p + 1) % 4)`, `% n()` too).
- Grounding: old section; verified t6.idp (successor existential, offset disjunction both parse and solve).
- Products: old section; verified t5.idp (`l(t) = k => c(t) = k * p(t)` gives s=20 model).
- Symmetry: verified t2 (`j = i + 1 => x(i) < x(j)`).
- Implied: `#{ ... } = 2` count verified in t2; old section implied-totals idea.
Commands: podman run --rm --network=none --entrypoint idp-engine -v $PWD:/w:Z localhost/dcp-eval/idp_z3:v1 /w/tN.idp

## Fix pass
- Ran combined program fix_idp_z3/a.idp (count matrix, inverse y(x(q))=q, `x((q+1) % n())`, product split, successor existential, offset disjunction, `l(i) =< l(j)` symmetry, implied count) via `podman run --rm --network=none --entrypoint idp-engine -v $PWD:/w:Z localhost/dcp-eval/idp_z3:v1 /w/a.idp` -> "Model 1" with correct values (all constraints satisfied; first draft was UNSAT only because of my contrived values).
- Changed: Symmetry now `x(i) =< x(j)` with note that `<` only when values must differ (strict order wrongly forbids ties); Lookups index uses `% n()` with `n: () -> Int` instead of hard-coded 4, so the index stays inside the type. No performance claims were present.
