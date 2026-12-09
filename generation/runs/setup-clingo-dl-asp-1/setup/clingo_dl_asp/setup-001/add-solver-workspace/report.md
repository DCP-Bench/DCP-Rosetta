# add-solver report: clingo-dl (clingo_dl_asp)

**Decision: ready.** Integration `solvers/clingo_dl/asp/` (id `clingo_dl_asp`, image `dcp-eval/clingo_dl_asp:v1`), standalone skill `solvers/clingo_dl/skills/dcp-clingo-dl/`.

- Tested: clingo-dl 1.5.1 and clingo 5.8.3 (pip wheels, MIT), Python 3.12.11, Docker. Locked with hashes in `solvers/clingo_dl/asp/requirements.txt`.
- Readiness: level 2, every check passed on the locked image, recipe `sha256:a6c15f678413aaf63656a3dc0c6546cdf64743bcfc06204c4c80a43641dbfbfb` (`solvers/clingo_dl/asp/readiness.json`; logs `readiness-final-*.log`). `check_integration.py clingo_dl_asp` exits 0 (48 checks).
- Skill: `generation.skills validate --project` and `rosetta-mentions` clean; standalone review by a fresh agent in its fourth round found nothing (`solvers/clingo_dl/standalone-review.json`); 9 assets pass `check_assets.py --image`; 12 evals (3 negative).
- Related skills: `dcp-clingo` (plain clingo) as source; no other.

## Design

Python module only. The runner turns the instance into facts, registers `ClingoDLTheory`, and solves. Because the package has no variable minimisation, the runner runs its own bound loop: a variable objective is declared with the facts `minimize_variable(V)` / `maximize_variable(V)`; a clingo `#minimize`/`#maximize` uses clingo's own optimiser. Outputs come from shown atoms or from difference-logic variables. Integers beyond 32 bits are refused rather than wrapped.

## Toy-test table (18 instances, `run_toy_tests.py`)

| Round | Agent | Result |
|---|---|---|
| 1 | fresh subagent | 18/18 (programs in `round-1/models`; first checked by hand only, rechecked afterwards with the checker: `round-1/results.txt`) |
| 2 | fresh subagent (after the skill's final edits) | 18/18 (`round-2/results.txt`) |

All problems pass: cryptarithm, graph-colouring, jobshop (ft06 optimal 55), knapsack, knapsack-all-optimal, n-queens, n-queens-all. Six of seven use plain clingo; only the job shop needs `&diff`.

## Known gaps

- Minor skill suggestions from the round-2 tester, not applied (a change would need another review round): no plain-clingo asset; tuple comparison `(J,K) < (L,M)` is only shown in the scheduling asset.
- `x :- .` gives clingo-dl's own "list index out of range"; not special-cased.
- A computed value that overflows 32 bits is not caught; only literals and instance integers are.
- The command-line application and the C/C++ interfaces are not covered.
- `tests/test_solvers.py` with `DCP_CONTAINER_TESTS=1`: the clingo_dl pilots pass; three failures not involving clingo-dl (`pindakaas_rust` pilot, `test_memory_limit`, `test_timeout_and_cleanup` leftovers) were seen in this checkout, which has many leftover `dcp-eval-*` containers. Hexaly pilots skipped for lack of a licence.
