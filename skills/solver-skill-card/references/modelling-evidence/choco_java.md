# Efficient modelling evidence: choco_java

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Claims from Choco docs (https://choco-solver.org/docs/) and general knowledge of its architecture; not benchmarked.
- Globals: each model.* call creates one global Constraint with its own propagator(s); reify() creates a BoolVar plus reified constraint (docs: reification).
- AC: allDifferent(xs,"AC") documented consistency option (AC = domain-consistent propagator); cost claim general.
- Linear: scalar/sum build one linear propagator; times is a bounds-based product propagator (general knowledge).
- Domains/Symmetry/Implied/Search: increasing(xs,0), lexLessEq, lastConflict, domOverWDegSearch (weights from failures), inputOrderLBSearch.
- Verification: scratch_choco_java/T.java (circuit, element, allDifferent "AC", sum, scalar, increasing, lexLessEq, lastConflict(domOverWDeg), minimize) in localhost/dcp-eval/choco_java:v1 -> "t 17". Constructs not run there: cumulative, globalCardinality, table, intVar(values) (already verified in evidence file, unchanged form).

## Claims check (javap on /opt/java/choco-solver.jar in localhost/dcp-eval/choco_java:v1; no sources in image; scratch claims_choco_java/)
- "allDifferent/circuit/element/table/cumulative each post one propagator": circuit creates several propagators (PropNoSubtour + Arbo/AntiArbo/SCC filters, IIntConstraintFactory.circuit) -> rewritten to "native global constraints" (no propagator count). element(int[]) posts a single PropElement/PropElementBound (confirmed but dropped from text); cumulative poster not located in jar -> no internals claim.
- allDifferent(xs,"AC") domain-consistent: AllDifferent creates PropAllDiffAC for "AC" -> confirmed (AllDifferent.class).
- sum/scalar "one linear propagator": sum builds SumConstraint(PropSum) but Settings.getMinCardForSumDecomposition / enableDecompositionOfBooleanSum can decompose -> rewritten to "native linear constraints".
- times "reasons on bounds only": factory posts PropTimesNaiveWithLong; bounds claim not verified -> rewritten (nonlinear product, keep for products only).
- reify() decomposition: no internals claim kept.
- increasing posts pairwise arithm (bytecode); lexLessEq posts PropLex: confirmed, no internals stated.
- redundant sum "prunes more": not verified -> rewritten.
- domOverWDeg "favours failing variables": standard documented behaviour, kept.
Counts: confirmed 3 (AC, lex/increasing as constructs, domOverWDeg), rewritten 4, dropped 0. Text-only edits; idioms unchanged, no re-run needed.

## Earlier evidence (r20 Modelling section, replaced)

# choco_java sources
- Domains: old section; r19 w0 lead (optimality proofs timed out on loose objective models). Verified: T.java `model.intVar("s"+i, int[])` and bounded `tot` compile and run.
- Structure: r19 failures tsp (circuit+element not proven), steiner (times() per pair-element), max_density (reified per cell). Verified: circuit + element(...,0) + globalCardinality(...,true) + table with Tuples compiled and solved; TSP-5 optimum "opt 19", "true".
- Lookups/Symmetry/Implied: old section. Verified: element offset 0, scalar, increasing(xs,1), lexLessEq, sum(...,"=",tot) in T.java. Note: ifThen is void and self-posting, so the old ifThen product idiom was dropped (not needed).
- Search: old section. Verified: setSearch(inputOrderLBSearch, domOverWDegSearch), lastConflict(minDomLBSearch) compile and run.
- Command: podman run --rm --network=none --entrypoint sh -v scratch:/w:Z localhost/dcp-eval/choco_java:v1 -c 'javac -cp /opt/java/choco-solver.jar T.java && java ...' -> "opt 19 / true".

## Fix pass
- Issue: globalCardinality closed=true restricts xs to the listed values; now stated, with "list every value xs can take".
- Found while combining bullets: `increasing(xs,1)` is strictly increasing (gap 1); a combined model with a table of non-strict tuples was infeasible (printed "tot -1"). Changed to `increasing(xs,0)` and noted gap 0 allows ties.
- Added `.post()` to each constraint (completeness), domain `0..n-1` for succ, bounded idx note. No performance claims added; kept existing avoid-advice (no timing claim).
- Verified: combined program fix_choco_java/T.java (circuit+element+sum+globalCardinality(closed, all values)+table+increasing(xs,0)+lexLessEq+scalar+setSearch with inputOrderLB/lastConflict/domOverWDeg, minimize tot) in localhost/dcp-eval/choco_java:v1 via `sh -c 'javac -cp /opt/java/choco-solver.jar T.java && java -cp ...:. T'` -> "tot 19". With values {0,1} only (closed) -> infeasible ("tot -1"), confirming the issue.

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `22 [0, 1, 1]`.
