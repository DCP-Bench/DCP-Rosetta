# Efficient modelling evidence: hexaly_python

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Sources: the installed `hexaly` 15.0 package in the image (`hexaly/optimizer.py` has signatures but no docstrings, so every API row was also run), the skill `solvers/hexaly/skills/dcp-hexaly` (SKILL.md, interfaces/python.md, references/formulations.md: lessons from the campaigns) and the accepted Hexaly models in `generated_models/` (157 models; call counts: `model.constraint` 501, `model.sum` 286, `model.int` 129, `model.bool` 88, `model.minimize` 36, `model.and_` 24, `model.or_` 23, `model.at` 17, `model.count` 14, `model.abs` 14, `model.maximize` 13, `model.array` 12, `model.list` 10, `model.iif` 5, `model.set` 3, `model.partition` 2, `model.distinct` 1). Hexaly's separate `hexaly.modeler` module (HexalyModeler, a modelling-language host) is not what the integration uses; the card covers `hexaly.optimizer`.
All runs: scratch programs under a temporary directory outside the repository, `docker run --rm --network=none --entrypoint python3 -v <scratch>:/w:ro <licence binding as the evaluator does> dcp-eval/hexaly_python:v1 -u /w/<file>.py`, i.e. run with the evaluator's licence binding.

Runs:
- Example from the card (extracted verbatim from the card file): `22 [0, 1, 1]`.
- Scratch program using every API form (variables, logic, arithmetic, arrays, `at`, `index`, `contains`, `sort`, `distinct`, lambdas over `model.range`, sets, intervals, optional interval, `presence`, two objectives, parameters): ran to a status and values.
- Semantics, each a tiny model: `/` -3.5, `//` -4, `%` -1, `**` 49.0 (float) for -7 and 2; `~`, `&`, `|` equal `not_`, `and_`, `or_`; `~c | d` is implication; `and_`/`or_`/`xor` take a list or generator; empty `model.sum` is 0; `model.at(grid, i, j)` and `arr[i]` agree and are 0-based; out-of-range index (i in 0..4 on a 3-array, maximise i) ends at i = 2, so it is infeasible not an error; `index(l, v)` is the position (-1 when absent); two-set `partition` runs; `a < b` on intervals gave end(a) <= start(b); optional interval with `presence` 0 runs; lexicographic objectives (max i+j, then min i gives (1, 4)); Python `if`, `and`, `not`, `min`, `max` raise `TypeError`; `.value` after leaving the `with` raises `HxError` (object no longer valid); `time_limit = 2.5` raises `ArgumentError`; with no time limit an unproven model (5x5 assignment as `count(distinct)`) was still running after 2 minutes.
- Status meaning: `x + y == 7` over `0..3` is `INCONSISTENT`; 6 pairwise-different values in `0..4` is `INFEASIBLE` after 3 s with duplicate values in the returned assignment.
- Gap limit: strongly correlated 40-item knapsacks, 3 seeds, default gap: `OPTIMAL` with 5241742 / 5248392 / 5241394 while gap limit 0 gave 5241751 / 5248421 / 5241659 (= bound).
- Threads: 6x6 job shop ft06 (optimum 55), one CPU, 20 s: `nb_threads` 1 and 2 end `FEASIBLE` bound 54; 4 proves 55 in 0.3 s.
- Formulations, 5x5 assignment, 4 threads, 10 s, gap 0: Booleans with sums `OPTIMAL` 36 in 0.01 s; pairwise `!=` with `model.array` lookups `OPTIMAL` 36 in 0.0 s; `count(distinct(...)) == n` `FEASIBLE` 36 bound 21 after 9.8 s; `model.list(n)` `FEASIBLE` 36 bound 21 after 10 s.
- Combined model (Booleans with one-hot sums, bounded `model.int` loads, load ordering for interchangeable bins, redundant total, `model.sum(load > 0 ...)`, `model.at(model.array(fees), used - 1)`, pairwise `!=` slots with a 2-D lookup, `model.iif`, `model.max` objective): `OPTIMAL 24`, equal to a brute force over all assignments and permutations (`brute 24`).
- Second combined model (intervals with `model.length`, a list with `model.count(order) == n` and `a < b` through `model.lambda_function`, two sets with `model.partition(a, b)` and `model.contains`, `model.abs`, `model.max`): objective 10 (makespan 9 + imbalance 1, the optimum), status `FEASIBLE`, which is the basis for "optimum often stays `FEASIBLE`".

## Claims check
1. Engine description "local search with bounds": confirmed by the run log and statistics (moves, accepted/rejected moves, "optimality gap", "bounds"); no internal claim beyond that.
2. Linear Booleans reach `OPTIMAL`, `distinct` and list forms stay `FEASIBLE`: confirmed by the 5x5 assignment run; stated as observed results, with no claim about why.
3. Pairwise `!=` also proves: confirmed (same run).
4. Tight domains `model.int(lo, hi)`: stated without an effect claim (no way to check the engine's use of bounds); the construct is verified.
5. Lookups `at(array(table), idx)` with bounded `idx`: confirmed in the combined model; "bounded idx" is a convention (an out-of-range index is infeasible, confirmed).
6. Direct expressions need no linearisation: confirmed (`max`, `iif`, `sum` of comparisons inside the objective in the combined model, optimum equals brute force).
7. Sequences and groups: constructs confirmed in both combined models and ft06; "optimum often stays `FEASIBLE`": confirmed on the second combined model (tiny, still `FEASIBLE`) and in the dcp-hexaly formulations notes.
8. Symmetry and implied rows: valid by construction and confirmed to leave the brute-force optimum unchanged; no speed claim made.
Counts: confirmed 6 (engine phrase, linear vs distinct/list, pairwise, lookups, direct expressions, sequences/groups), rewritten 1 (the dcp-hexaly claim that bounds come from linear structure became "observed results" without a cause), dropped 2 (internal-bounds claim for tight domains, speed claim for symmetry rows).

## Verification command and output
`docker run --rm --network=none --entrypoint python3 -v <scratch>:/w:ro <licence binding> dcp-eval/hexaly_python:v1 -u /w/comb.py` -> `OPTIMAL 24 [3, 4, 0, 2, 1] [5, 5, 4]` and the host brute force `brute 24`; card example -> `22 [0, 1, 1]`.

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `22 [0, 1, 1] (with the evaluator's licence binding)`.
