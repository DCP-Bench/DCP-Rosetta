# Efficient modelling evidence: pumpkin_rust

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Sources: pumpkin-* 0.5.0 crates from crates.io, unpacked in scratch_pumpkin_rust/src/.
- Scheduling: pumpkin-constraints src/constraints/disjunctive_strict.rs (doc: edge-finding, Vilim; posts propagator on lower and upper bound); cumulative.rs (doc: time-table reasoning, TimeTable*Propagator). ArgDisjunctiveTask{start_time, processing_time} in pumpkin-propagators. NEW construct, verified: scratch_pumpkin_rust/main.rs compiled in image (rustc --extern pumpkin_solver=/opt/rust/deps/libpumpkin_solver-*.rlib -L dependency=/opt/rust/deps) output `st=[2, 6, 4] a=3 b=0 xs=[false, false, true]` (3 tasks durs 2,3,2 non-overlapping). cumulative verified earlier (evidence file).
- Linear: arithmetic/inequality.rs (LinearLessOrEqualPropagatorArgs); boolean.rs (boolean_less_than_or_equals -> less_than_or_equals over 0/1 domains). Verified in same run (boolean_less_than_or_equals 2,3,4 <= 5, clause).
- all_different: all_different.rs = double loop of binary_not_equals (decomposition, no global propagator).
- table: table.rs encode(): one fresh literal y per row, implications between value predicates and ys, one clause over ys.
- Domains: old section / evidence (new_sparse_integer used in accepted models).
- Reification: pumpkin-core constraints/mod.rs default reify = implied_by(l) + negation.implied_by(!l). binary_not_equals/binary_equals/implied_by in same run compiled.
- Symmetry: old verified construct (evidence file); implied totals: old section.

## Claims check
- disjunctive_strict: confirmed (pumpkin-constraints disjunctive_strict.rs post(): lower-bound and mirrored upper-bound DisjunctiveConstructor, edge-finding doc). Rewritten to "two propagators".
- cumulative time-table: confirmed (cumulative.rs doc + TimeTable*Propagator match in post()).
- less_than_or_equals single linear propagator: confirmed (arithmetic/inequality.rs Inequality::post = LinearLessOrEqualPropagatorArgs).
- boolean_less_than_or_equals: confirmed (boolean.rs -> less_than_or_equals over scaled 0/1 vars).
- equals: rewritten (equality.rs: 2 terms BinaryEqualsPropagator; else two less_than_or_equals).
- all_different pairwise binary_not_equals: confirmed (all_different.rs double loop; NotEqual 2 terms -> BinaryNotEqualsPropagator).
- table one literal per row + implications: confirmed (table.rs encode()).
- reify/implied_by: confirmed (pumpkin-core constraints/mod.rs reify = implied_by(l) + negation.implied_by(!l)).
- domains bullet: no internals claim, kept.
- symmetry ordering via less_than_or_equals: no internals claim, kept; "Σ capacity ≥ Σ demand" rewritten to name construct (extra less_than_or_equals), no effect claim.
Counts: confirmed 7, rewritten 3, dropped 0. No new idiom forms (constructs already compiled in earlier run).

## Earlier evidence (r20 Modelling section, replaced)

# pumpkin_rust sources
All constructs compiled and ran in localhost/dcp-eval/pumpkin_rust:v1 (rustc against /opt/rust/libdcp_pumpkin.rlib, scratch <r-dir>/r20/scratch_pumpkin_rust/main.rs); output line: `a=4 b=5 c=6 xs=[0, 1, 2] idx=2 val=2 st=[6, 0]` (sparse, table, binary_less_than, element over vars, reify, implied_by, clause, cumulative, all_different, maximum all posted together; no search lever: the brancher is fixed default).
- Domains: old section; accepted models use new_sparse_integer (8 uses); r19 guards_and_apples failed with over-tight hand-derived bounds (unsat).
- Structure: accepted models use equals/all_different/boolean_equals/table/cumulative most; tsp model uses all_different + rank/implied_by (works, slow proof); old section.
- Lookups: old section; element needs variables (verified signature element(idx, Vec<Var>, val, tag)); table used in 22 accepted calls.
- Symmetry: binary_less_than verified (not in the API list, exists in pumpkin_solver 0.5.0).
- Implied: old section, standard.
- Encoding size: implied_by used in accepted climbing_stairs model; verified together with reify above.

## Fix pass
Changes: tour idiom completed (succ/rank domains 0..n, all_different(succ), rank[0]=0 base case, self-loop exclusion `clause(vec![!b])` for i==j, rank link only for j!=0); the reify/implied_by conflict resolved (reify for succ[i]=j link, implied_by for the one-way rank consequence); lookup idx stated as bounded; "all_different on predecessors" replaced by `all_different(rank, tag)` (tested); unverified "avoid n^4 literals" dropped; wording trimmed to fit 1100 chars. No performance claims remained.
Verified: fix_pumpkin_rust/main.rs (4-node tour with all those pieces + table cost lookup + boolean_equals + equality objective var <= 8) compiled with rustc in localhost/dcp-eval/pumpkin_rust:v1; output `succ=[1, 2, 3, 0] rank=[0, 1, 2, 3] total=8 cnt=6 idx=1` (valid tour, cost 8 = optimum, boolean_equals 2+4=6, table lookup idx=1 for out=7).
Also: Symmetry now gives non-strict `less_than_or_equals(vec![a.scaled(1), b.scaled(-1)], 0, tag)` (ties allowed) with `binary_less_than` for strict; re-ran main.rs with this posted: `succ=[3, 0, 1, 2] rank=[0, 3, 2, 1] total=8 cnt=6 idx=1` (cost[0]=2 <= cost[1]=3 holds).

2026-12-09: the example now builds the model in a function (C++: constructor) from its data, then solves and prints. Run in its dcp-eval image: `22 [false, true, true]` (rustc --edition 2021 against /opt/rust/deps).
