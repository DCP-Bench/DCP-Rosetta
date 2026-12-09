# Efficient modelling evidence: clingo_asp

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Claims: native aggregates (clasp cardinality/weight constraints) - potassco guide, "aggregates" translation; pairwise at-most-one n^2 = grounding arithmetic. Domain/helper/ge/symmetry/implied: kept from verified evidence file (a.lp, c.lp, g.lp, h.lp). "joined over all instances" = grounding semantics.
New/changed constructs verified: scratch_clingo_asp/e.lp (per-item dom, one-hot, #sum helper with cap(C), #count lower bound, #minimize C*V tuples, weak constraint [C@2,I]); podman run ... python3 -m clingo /w/e.lp 0 -> OPTIMUM FOUND, 7 models, Optimization 3 3.
Not re-run: order encoding ge (verified c.lp earlier, unchanged).

## Claims check
- "Aggregates become one native cardinality or weight constraint": REWRITTEN. gringo --pre output (claims_clingo_asp/v.lp vs v2.lp) shows small aggregates are translated into the same 247 ground rules whether written pairwise or as #count; not always native. Now only says bounds are stated once and pairwise grounds to n^2 rules (confirmed by count).
- "atoms = items x domain": confirmed (t.lp --pre shows 12 x atoms for domains 3+4+5; grounding arithmetic).
- Order encoding "one atom per threshold": confirmed (u.lp --pre: one ge atom per win).
- "@P gives lexicographic levels": confirmed by clingo docs (priority levels in weak constraints/#minimize); no internals claimed.
- Symmetry / implied / helper bullets: no internals claims; combined rerun w.lp OK.
Totals: confirmed 3, rewritten 1, dropped 0.

## Earlier evidence (r20 Modelling section, replaced)

# clingo_asp sources (all runs: podman ... --entrypoint sh localhost/dcp-eval/clingo_asp:v1 -c "python3 -m clingo /w/X.lp 0"; clingo 5.8.2; files in scratch_clingo_asp/)
- Domains: r19 w2 (R1/A2/A3): per-item bounds fixed diet, fixed_charge; global/max-value one-hot ranges blew grounding (diet, broken_weights, cutting_stock). a.lp: optimum -20 (OPTIMUM FOUND). Kept from old section.
- Structure: old section's two-sided choice; b.lp -> 6 models (4!/4 with two ordered pairs) ; all-different `{x(I,V):I=1..3} 1 :- val(V)` in e.lp (SATISFIABLE); tour succ+reach (r19 w0: tsp position-indexed at(I,P) never left grounding, succ+reach found tours in 0.02 s) d.lp: Optimization 8, OPTIMUM FOUND.
- Wide ranges: accepted aircraft_landing model uses ge/threshold encoding with nesting constraint; c.lp: Optimization 2, OPTIMUM FOUND (value-lower-bound semantics checked).
- Lookups: r19 A2 bullet 2 (split long bodies, fixed n_fractions); tot(S) = a.lp; #max helper f.lp OPTIMUM FOUND, s(0,0) s(1,3) s(2,5) (info "tuple ignored #inf" is harmless).
- Symmetry: old section; h.lp with p(K+1,..) ordering -> p(0,0) p(1,1) p(2,2) p(3,3), 1 model (valid for interchangeable positions only).
- Implied: old section; g.lp #count group + total: SATISFIABLE y(0) y(1) y(4).
- Dropped: Search (#heuristic only acts with --heuristic option, not controllable from model); data-convention advice (fixed elsewhere).

- Revision: trimmed to <=1100 chars; merged Wide ranges+Lookups into 'Small grounding' (helper tot(S) = a.lp, ge encoding = c.lp, both verified earlier); dropped pairwise all-different warning, #max helper and tour/at(I,P) warning text; no new constructs. Kept r19-proven: per-item domain bounds, split long bodies/#sum joins.
- Revision 2: added base case reach(0). to the tour idiom; re-ran d.lp (same encoding, reach(0) base): next(0,1) next(4,3) next(2,4) next(1,2) next(3,0) = 0-1-2-4-3-0, a single Hamiltonian cycle over 5 nodes, OPTIMUM FOUND.

## Fix pass
- Ran fix_clingo_asp/t.lp (combines per-item domains, #sum helper with cap(C), two-sided permutation + ordering, tour with both choice rules + reach(0), all-different, #count total with total(N), ge order encoding): `podman run --rm --network=none --entrypoint sh -v $PWD:/w:Z localhost/dcp-eval/clingo_asp:v1 -c "python3 -m clingo /w/t.lp 0"` -> SATISFIABLE, 2079360 models, first has a valid single cycle next(0,2) (2,4) (4,1) (1,3) (3,0).
- Changes: tour idiom now writes the second `1 { next(I,J) : arc(I,J) } 1 :- node(J).` rule explicitly; `S > cap` (unbound constant) -> `cap(C), S > C`; Implied `!= N` was unsafe -> `!= N, total(N)`; Symmetry bullet says it applies to interchangeable items only. No performance claims present beyond atom-count fact (items x domain). Ordering uses `>` so ties are allowed.
