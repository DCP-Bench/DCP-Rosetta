# Efficient modelling evidence: eclipse_clp

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Effect claims:
- alldifferent: /opt/eclipse/lib/generic_global_constraints.ecl comment alldifferent/1 (ic_global): "stronger propagation behaviour ... checks for exhaustion of all sub-ranges".
- cumulative: /opt/eclipse/lib/ic_edge_finder.ecl header: "stronger propagation than the ic_cumulative library".
- Other bullets describe constructs only (verified in evidence file: element, reified product, ordered, lex_le, occurrences, table, circuit, sum, search/indomain_split).
Run (scratch_eclipse_clp/a.ecl: ic_global import alldifferent, ic_edge_finder cumulative, ordered, minimize with search first_fail indomain_split): eclipse.exe -f a.ecl -e main -> "[0, 2, 5] 7".

## Claims check
- alldifferent (ic_global) stronger propagation: confirmed, /opt/eclipse/lib/generic_global_constraints.ecl:1278-1279.
- ic_edge_finder stronger than ic_cumulative: confirmed, /opt/eclipse/lib/ic_edge_finder.ecl:59.
- "replace pairwise reified tests" for occurrences/table/circuit: rewritten to "state these directly" (no internals).
- reified small-domain factor "not P#=X*Y": rewritten to describe the construct only (no effect claim).
- Other bullets (element, domains, ordered/lex_le, implied sums, search): construct descriptions only, no internals claims; unchanged. Rewrites are text-only, constructs unchanged (already run: [0,2,5] 7).

## Earlier evidence (r20 Modelling section, replaced)

# eclipse_clp modelling section: sources and verification
Scratch: <r-dir>/r20/scratch_eclipse_clp/ (t1/t2/t3.ecl run via eclipse.exe in the image).
- Domains: old card section; `X :: [1,4,7]` ran OK (t1 dom).
- Structure: tsp accepted model uses circuit + element; r19 failures steiner (P #= XA*XC products) and big_bang2 (per-pair boolean sums) timed out. circuit+element+search ran OK (t2 circ, sum 14); occurrences ran OK (t1 occ), table with ic_mdd OK (t1 table), cumulative with ic_edge_finder OK (t3 cum). 4 accepted models use occurrences, 57 alldifferent.
- Lookups: 28 accepted models use element; reified product `(Lv #= 2) => (C #= 2*P2)` OK (t1 reif).
- Symmetry: `ordered(=<, Zs)` OK (t2 ordered, needs ic_global); `lex_le(A,B)` OK (t1 lexle).
- Implied: `sum(Bs) #= 2` OK (t1 sumb); advice from old section.
- Search: 164/164 accepted models define search_goal with search/6 first_fail indomain_min; indomain_split ran OK (t3 split2).
- Not named (unverified or broken): gcc/increasing do not exist in ic_global (abort in t2), so left out.

## Fix pass
- Added `:- import alldifferent/1 from ic_global.` (review: ic + ic_global makes alldifferent/1 ambiguous and aborts); moved lib(ic_global) into one statement covering occurrences/ordered/lex_le; added `I :: 1..N` to the element lookup; dropped "(both lib(ic_global))" duplication. No performance claims were present. Minimise form left out (card covers branch_and_bound).
- Verified combined program fix_eclipse_clp/a.ecl (lib ic, ic_global, ic_mdd, branch_and_bound + import; circuit+element, alldifferent, ordered, occurrences, table, sum, lex_le, element with bounded index, reified product, search first_fail + indomain_split inside minimize) via `podman run --entrypoint sh ... eclipse.exe -f a.ecl -e true`. Output: `[](2, 3, 4, 1) - 11 - 1 - 2 - [1, 2, 3] - [0, 1, 1] - 3 - 0` (optimal tour cost 11 correct).

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `22 [0, 1, 1] (eclipse.exe -f file -e main)`.
