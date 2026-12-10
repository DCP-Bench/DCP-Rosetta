# Efficient modelling evidence: picat

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Verified in scratch_picat/m.pi (run: podman run --rm --network=none --entrypoint sh -v $PWD:/w:Z localhost/dcp-eval/picat:v1 -c 'cd /w; /opt/picat/picat m.pi') -> [21,[3,1,4,2],[1,2,3,4]]
 (all_distinct, circuit, element, sum, count, increasing, ff+$min, domains, 0/1 sum all ran). Other constructs (cumulative, regular, table_in, lex_le, reification) verified in earlier evidence file.
Claims: native globals = cp.pi wraps bp.* built-in constraints (/opt/picat/lib/cp.pi); "many small propagators" = decomposition into individual constraints (structural). Nonlinear/linear: descriptive only. Reification: construct description only (B #<=> (X #= K) in card API). ff: card/evidence (smallest domain first). sat -> CNF: Picat sat module (lib/sat.pi).

## Claims check
- all_distinct, circuit, cumulative, element, table_in "one built-in constraint": confirmed (/opt/picat/lib/cp.pi lines ~207-300: each wrapper makes a single bp.* call). Verified in claims_picat/m.pi -> [21,[3,1,4,2],[1,2,3,4],0].
- "count is a native global": REWRITTEN. cp_sat_mip_smt.pi:1322-1357: count posts one reified B #<=> (V #= E) per item plus a sum. Bullet now says 0/1 variable per list item.
- "regular is native": DROPPED from list (common_constr.pi:21-42: built from table_in over transition tuples).
- "increasing / lex_le": no internals claim kept (increasing = chain of #=<, cp_sat_mip_smt.pi:1370; lex_le is a Picat-level watcher, cp.pi:319+).
- Nonlinear (*, div, mod, abs): rewritten to descriptive only ("prefer linear forms"); no internals.
- Reification: rewritten to "0/1 variable per condition" (construct meaning only).
- ff / default left-to-right: option semantics per Picat guide (solve options), no engine internals claimed.
- Dropped the "Implied" bullet (it relied on count being native).

## Earlier evidence (r20 Modelling section, replaced)

# picat sources
- Domains: r19 picat_w0 failures (rcpsp Makespan declared without domain; tsp/still_life $min/$max over loose objective). Verified in scratch a.pi (`Tot :: 0..100`, `Z :: [1,4,7]` ran, output `[12,[2,3,4,1]]`, `[1,1,4]`).
- Structure: accepted models use circuit(2), cumulative(3), table_in(12), regular(1). Verified a.pi: circuit+element+ff min gave `[12,[2,3,4,1]]`; cumulative min makespan `[9,[0,3,6]]`; table_in ok `[1,2,3]`; b.pi regular(X,3,2,M,1,[3]) gave `[1,1,1,1,2,1]` (M row = state, col = symbol, 0 fails). water_bucket timeout: big table_in over all state pairs; advice keeps table_in for allowed pairs only.
- Lookups: element used in 31 accepted models; a.pi verified. Split-on-value product verified in b.pi: `[1,5,5]`.
- Symmetry: increasing (a.pi `[1,2,3]`), lex_le (b.pi `[[1,2,3],[1,2,3]]`).
- Implied: generic; count(3,X,#>=,0) form verified in a.pi.
- Search: r19 test ff alone did not clear all timeouts (tsp, still_life json:2) but ff helped still_life json:1 (6.9 s to 3.9 s); verified `solve([ff,$min(Tot)],...)`, `[ffd]`, `[min]`, `[down,ff]` run in b.pi.

## Fix pass
- Search: dropped unsupported "ff beats leftmost" claim; now states what ff/ffd/default order do.
- Structure: table_in example now concrete with `{..}` tuples (a list of `(1,2)` tuples raised tuple_list_expected).
- Lookups: element index bounded `Idx :: 1..Len`. Symmetry: "fix the first" removed, `increasing` noted as ties allowed (non-strict).
- Verified combined program fix_picat/m.pi: `podman run --rm --network=none --entrypoint sh -v fix_picat:/w:Z localhost/dcp-eval/picat:v1 -c 'cd /w; /opt/picat/picat m.pi'` gave `[6,[2,3,4,1]]`, `[9,[6,3,0]]`, `[1,2,1,1,1]` (regular), `[2,3]` (table_in), `[4,20]` (product split), `[1,2,3]`, `ok`, `[[1,2,3],1]`. Final wc -m 1092.

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `[22,[0,1,1]]`.
