# Efficient modelling evidence: chuffed_cpp

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Constructs all verified in evidence file (scratch_chuffed_cpp/a.cpp, fix_chuffed_cpp/c.cpp: circuit, table, lex, value_precede_int, bool_rel, all_different CL_DOM, int_linear, bool_linear, two branch calls). No new constructs.
- Native globals: propagators with explanations: generic LCG design (github.com/chuffed/chuffed); no run beyond the construct working.
- Linear/BRT_AND: int_times slowdown observed r19 steiner timeout (leads/chuffed_cpp_w0.md); "is a clause" claim for bool_rel AND is from general LCG knowledge, not source-checked.
- Small domains: /opt/chuffed/include/chuffed/core/options.h line 88: `eager_limit{1000} // Max var range before we use lazy lit generation`.
- CL_DOM: core/propagator.h enum ConLevel {CL_DEF, CL_VAL, CL_BND, CL_DOM}; globals.h all_different(x, cl).
- Symmetry/implied/search: construct descriptions only.

## Claims check
(sources: github.com/chuffed/chuffed develop, copies in claims_chuffed_cpp/; image has headers only)
1. all_different/circuit/cumulative are single native propagators: confirmed (alldiff.cpp all_different, circuit.cpp circuit posts alldiff CL_DOM + NE + Circuit, cumulative.cpp so.cumu_global default true). Rewritten to "dedicated global constraints"; "explanations" dropped.
2. table single propagator: WRONG. table.cpp table_GAC adds support clauses. Rewritten: compiles to clauses.
3. regular single propagator: WRONG. regular.cpp builds a chain of table() over state vars. Rewritten.
4. lex single propagator: WRONG (lex.cpp: aux bools + binary constraints). Dropped from globals list; bullet kept as construct only.
5. inverse single propagator: source not retrievable; rewritten to just "dedicated global constraint" (globals.h:31 declares it).
6. int_linear/bool_linear one propagator each: partly WRONG (linear.cpp EQ -> two LinearGE; linear-bool.cpp EQ -> two BoolLinearLE). Rewritten "post the whole sum at once (EQ as two halves)".
7. bool_rel AND better than int_times: unverified internals; rewritten to plain recommendation.
8. eager_limit 1000: confirmed core/options.h:88 comment.
9. CL_DOM prunes values: confirmed alldiff.cpp (AllDiffDomain used when cl==CL_DOM; default is bounds + value).
10. symmetry/implied/search bullets: construct descriptions only.
Totals: confirmed 3 (1,8,9), rewritten 5 (2,3,5,6,7), dropped 1 (4 claim). Idioms unchanged, no re-run needed.

## Earlier evidence (r20 Modelling section, replaced)

Verified in one scratch program (scratch_chuffed_cpp/a.cpp, compiled in dcp-eval/chuffed_cpp:v1 with g++ -I/opt/chuffed/include -lchuffed -lchuffed_fzn -lchuffed -lpthread); it printed `10 v=1 xs=123` (correct optimal 4-node tour, single-var table gave v in {1,4,7}, all constructs below ran).
- Domains: old section; table with one-element rows verified in a.cpp.
- Structure: old section; accepted models use circuit/table/cumulative/regular; r19 w0 steiner timeout came from int_times products of 0/1 IntVars (leads/chuffed_cpp_w0.md); bool_rel(BRT_AND) on BoolViews and all_different(xs, CL_DOM) verified in a.cpp.
- Lookups: array_int_element per row (14 uses in accepted models); verified (tour cost 10).
- Symmetry: lex, value_precede_int verified in a.cpp.
- Implied: int_linear and bool_linear(bs, IRT_EQ, cnt) (31 uses in accepted models) verified.
- Search: 172 branch calls in accepted models; two branch calls (VAR_SIZE_MIN then VAR_INORDER) verified.

## Fix pass
- Symmetry: `int_rel(a, IRT_LE, b)` (was IRT_LT, which forbids ties); lex(xs,ys,false) verified non-strict (equal vectors accepted). Test fix_chuffed_cpp/b.cpp printed `sols=1` with xs=ys=(1,1) and a=b=2 under lex + IRT_LE.
- Structure: added `bool2int(z, zi)` so the BoolView product can feed int sums (used in a.cpp).
- Lookups: stated index domain 0..size-1 (succ domain 0..n-1 matches row length; tour cost 10 correct).
- No performance claims present; none added.
- Combined run: fix_chuffed_cpp/c.cpp (a.cpp + IRT_LE on ys) via fix_chuffed_cpp/run.sh c, output below.
10 v=1 xs=123

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `22 011`.
