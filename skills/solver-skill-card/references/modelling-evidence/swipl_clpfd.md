# Efficient modelling evidence: swipl_clpfd

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Notes (swipl_clpfd). Constructs all previously verified in modelling-evidence/swipl_clpfd.md (circuit, all_distinct, global_cardinality, cumulative, tuples_in, automaton, element with I in 1..N, scalar_product, sum, chain, lex_chain, labeling [ff,min(Obj)], leftmost/down). `bisect` is a documented labeling option (manual clpfd, labeling/2); not newly run.
- Globals single propagators / all_distinct stronger: manual https://www.swi-prolog.org/man/clpfd.html (all_distinct "complete propagation", all_different weaker). Reified weak propagation: manual reification section says reified constraints propagate weakly; also evidence w0 class R timeouts.
- Linear: manual sum/3, scalar_product/4 are linear constraints; nonlinear X*Y, //, mod, abs get auxiliary variables (manual "arithmetic constraints" compilation to auxiliary variables).
- ff = "smallest domain" per manual labeling/2.
- Other bullets: evidence file (w0/w2, fix pass); no new effect claims.

## Claims check (clpfd.pl at /usr/lib/swipl/library/clp/clpfd.pl in image; copy in claims_swipl_clpfd/)
- all_distinct dedicated propagator (pdistinct, line 2165-2170): confirmed. "propagates more than all_different": confirmed (line 2131 "weaker propagation").
- circuit/cumulative/tuples_in/automaton/global_cardinality "single propagators": dropped (circuit adds neq constraints + pcircuit, 6584; tuples_in uses freeze, 4118; automaton builds relations, 6909; gcc posts pgcc_check + more, 6223). Now only named as globals.
- global_cardinality keys cover domain: confirmed (6223-6240, Xs ins Drep of keys; run t3 gave 1-1-2 from 1..3). Counts: dropped bounds advice, Nums are restricted to 0..L automatically; example lists all keys.
- reified #<==> weak: manual reification section / pre-existing evidence; kept as general advice without internals claim (not engine-internal).
- sum/scalar_product one linear propagator: rewritten; confirmed only for #= with var/integer right side (scalar_product_eq via scalar_product_, 2197-2220); otherwise sum/5 decomposition (2223).
- X*Y, //, mod, abs "auxiliary variables": dropped (run t1: X*Y posts a single clpfd constraint, no aux var shown).
- element: rewritten, confirmed (6158-6172: element_ posts reified implication per position + pelement).
- ff smallest domain, chain, lex_chain, labeling options: describe only function; ff per manual labeling/2.
- Combined run t.pl (t2: gcc, sum, scalar_product, element, chain, lex_chain, all_distinct, labeling [ff,min]) succeeded: [1,2,3]-6-14-3.
Totals: confirmed 5, rewritten 3, dropped 3.

## Earlier evidence (r20 Modelling section, replaced)

# swipl_clpfd sources
Based on old section (83dcfc909), r19 leads swipl_clpfd_w0.md / w2.md. Scratch: r20/scratch_swipl_clpfd/t.pl, run with
`podman run --rm --network=none --entrypoint swipl -v $PWD:/w:Z localhost/dcp-eval/swipl_clpfd:v1 -q -g halt /w/t.pl`.
- Domains: old section; w0 failures O (slow optimum proofs: jobshop, tsp, cutting_stock) motivate bounded Obj. Verified: `Obj #= max(A,B)+2` with labeling min -> `[0,2]-4`.
- Structure: circuit/all_distinct/cumulative/disjoint2/automaton/tuples_in from old section and accepted models; reified-boolean models timed out (w0 class R: big_bang2, basketball, flow_free), global_cardinality as alternative. Verified: circuit with `S1 in 2\/3` -> `[2,3,4,1]`; all_distinct+chain -> `[1,2,3]`; global_cardinality -> `[1,1,1,2]-3-1-5`; tuples_in -> `2-3`; automaton -> `[0,0,1]`; cumulative with duration 0 -> `failed0` (hence "duration > 0"); with duration 2 -> `[0,2]-4`.
- Lookups: `element(I,[10,20,30],V), V#>15` -> `2-20`; scalar_product with `#=` -> `2-1`.
- Symmetry: `lex_chain` -> `[1,1,1,1]`; chain verified above.
- Implied: old section; `sum` verified in global_cardinality test.
- Search: w0 (graceful graphs: leftmost solves, ff times out; all_interval: max) and w2 (leftmost hurt quasigroup, so ff stays default and alternatives only if slow). Verified: `labeling([leftmost,down],L)` -> `[3,2,1]`; `labeling([max(Tot)],[Tot|Xs])` -> `22-[0,1,1]`.

## Fix pass
Combined scratch program fix_swipl_clpfd/t.pl (use_module(library(clpfd)); run: `podman run --rm --network=none --entrypoint swipl -v $PWD:/w:Z localhost/dcp-eval/swipl_clpfd:v1 -q -g halt /w/t.pl`). Outputs: circuit+all_distinct `[2,3,4,1]`; global_cardinality+sum+chain `[1,1,1,2],3,1,5`; scalar_product+sum+bounded Obj with `labeling([ff,min(Obj)],Bs)` `[1,1,0],12`; `I in 1..3, element` `2,20`; tuples_in `2,3`; automaton `[0,0,1]`; lex_chain with ties `[[2,1],[2,1]]`; cumulative+`labeling([leftmost,down])` `[5,3]` (note: result of this tiny run, not a claim); disjoint2+`labeling([max])` `[0,2]`; all idioms compatible.
Changes: (1) element index now bounded `I in 1..N` (unbounded index variable fault); (2) "not all_different" rewritten as "stronger propagation than all_different/pairwise #\=" (documented SWI semantics: all_distinct is the stronger propagator) instead of bare prohibition. chain/lex_chain allow ties (#=<), no strict-order fault. Final wc -m 1071.

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `22 [0,1,1]`.
