# Efficient modelling evidence: minizinc_gecode

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

- Native globals / Disjunctive: read /usr/local/share/minizinc/gecode/fzn_*.mzn in image: circuit->gecode_circuit, regular->gecode_regular, table_int->gecode_table_int, global_cardinality->gecode_global_cardinality, cumulative->gecode_cumulatives, bin_packing_load->gecode_bin_packing_load, all_different_int is a native FlatZinc builtin; fzn_disjunctive_strict uses gecode_schedule_unary if all durations fixed, else pairwise s[i]+d[i]<=s[j] \/ s[j]+d[j]<=s[i].
- Linear/aux: MiniZinc flattening of nonlinear ops introduces auxiliary variables (general MiniZinc behaviour); linear -> int_lin constraints.
- Run: scratch_minizinc_gecode/e.mzn (disjunctive, bin_packing_load, circuit, all_different, increasing, seq_search first_fail/dom_w_deg/indomain_split, minimize) -> `[1, 3, 0, 6][1, 1, 2, 2][5, 5]20`, optimal. -c fzn with fixed d contains schedule_unary (2 matches); with var durations 0 matches.
- Symmetry, lookups, implied, search: kept from evidence file (verified a.mzn/c.mzn).

## Claims check
1. all_different/circuit/table/regular/global_cardinality/cumulative/bin_packing_load -> native Gecode constraints: confirmed (gecode/fzn_*.mzn: gecode_circuit, gecode_table_int, gecode_regular, gecode_global_cardinality, gecode_cumulatives, gecode_bin_packing_load; fzn_all_different_int builtin). "one propagator" count: rewritten to "native Gecode constraints" (propagator count not verifiable from mzn files).
2. disjunctive fixed d -> native unary: confirmed (fzn_disjunctive_strict.mzn: gecode_schedule_unary if all is_fixed, else pairwise \/); "propagator" wording rewritten.
3. Linear sum with data weights -> int_lin_eq; var*var/div/mod/abs -> int_times/int_div/int_mod/int_abs with introduced vars: confirmed by run (minizinc -c fzn output); "one linear propagator" rewritten to the FlatZinc constraint names.
4. Symmetry/tight domains/implied/search bullets: no internals claims; combined run OK.

## Earlier evidence (r20 Modelling section, replaced)

# minizinc_gecode modelling section: sources
- Domains / Lookups / Symmetry / Implied: kept from the old (83dcfc909) section, which matched accepted-model idioms (all_different 85 uses, global_cardinality 7, table 4, circuit 2 in generated_models). value_precede_chain and lex_lesseq added as value/row symmetry.
- Structure: circuit with restricted successor domains from old section; globals cumulative/disjunctive/regular/table/global_cardinality present in accepted models. Verified in scratch_minizinc_gecode/a.mzn and b.mzn.
- Search: few accepted models use annotations, so this is generic advice; r19 w0 failures were output-form (card/API issue), not modelling, so none are encoded here.
- Verification: `podman run --rm --network=none --entrypoint minizinc -v $PWD:/w:Z localhost/dcp-eval/minizinc_gecode:v1 --solver gecode /w/a.mzn` -> `[5, 1, 4, 2, 3] 12 [1, 2, 3, 1][1, 2, 3, 2]` (circuit with set-restricted domains, element via d[i,succ[i]], increasing, lex_lesseq, value_precede_chain, global_cardinality, table, cumulative, seq_search with first_fail/dom_w_deg/indomain_split, minimize). b.mzn -> `[1, 1, 1, 1][0, 2, 0][true, false]` (regular, cumulative, disjunctive, int_search smallest, sum of bools).

## Fix pass
- Changes: added `include "globals.mzn";` (Domains); dropped the unverified "a path adds a dummy node"; Lookups now say the index variable is declared inside the index set; Symmetry notes `increasing` allows ties vs `strictly_increasing`. No performance claims were present.
- Verified: fix_minizinc_gecode/c.mzn combines circuit with set-restricted domains, d[i,succ[i]], set-domain var, increasing, lex_lesseq, value_precede_chain, global_cardinality, sum of bools, cumulative, disjunctive, seq_search(first_fail/dom_w_deg/indomain_split) + minimize, run via `podman run --rm --network=none --entrypoint minizinc -v $PWD:/w:Z localhost/dcp-eval/minizinc_gecode:v1 --solver gecode /w/c.mzn` -> `[5, 1, 4, 2, 3] 12 4 [1, 1, 1, 1] [1, 1, 2, 3] [true, true, false] [0, 2, 0]` (optimal). e.mzn: strictly_increasing -> [1,2,3]; increasing with q[1]=q[2] -> [1,1,1] (ties allowed).

### Levels-v2 study (2026-12-09)

Run in minizinc_gecode:v1. A model that uses `all_different` without `include "globals.mzn"`
fails with "type error: no function or predicate with name `all_different' found"
(5 with-skill models). `show` on a 2-D array prints it flat (`[0, 1, 2, 1, 2, 3]`), while
`showJSON` keeps the rows (`[[0, 1, 2], [1, 2, 3]]`). The example now includes globals.mzn,
names its objective `objective` and prints one JSON object (`{"objective": 22, "x": [false,
true, true]}`). The Search bullet (`solve :: seq_search(...)`) was dropped. An annotated solve
item cannot be rewritten to enumerate optima, and models copied it against their
integration's rules. Gecode's default search is used instead.

2026-12-09: the example now builds the model in a function (C++: constructor) from its data, then solves and prints. Run in its dcp-eval image: `{"x": [false, true, true]}`, status OPTIMAL_SOLUTION (minizinc 2.9.3 --solver gecode; --output-objective prints nothing beside an output item).
