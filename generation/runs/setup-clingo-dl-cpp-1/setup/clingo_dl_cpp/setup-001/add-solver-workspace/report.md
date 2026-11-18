# add-solver report: clingo-dl, C++ interface (clingo_dl_cpp)

**Decision: ready.** Integration `solvers/clingo_dl/cpp/` (id `clingo_dl_cpp`, image `dcp-eval/clingo_dl_cpp:v1`), added as the `cpp` interface of the existing skill `solvers/clingo_dl/skills/dcp-clingo-dl/` (`interfaces/cpp.md`, `assets/cpp/`).

- Tested: clingo-dl 1.5.1 and clingo 5.8.3 from conda-forge (MIT), installed by micromamba from the hashed `conda-lock.txt`; g++ 12.2, CMake 3.25, C++17, Docker.
- Readiness: level 2, all 33 checks passed (`solvers/clingo_dl/cpp/readiness.json`, recipe `sha256:...` in the record). `check_integration.py clingo_dl_cpp` exits 0 (49 checks). The pilot `tests/fixtures/model_clingo_dl.cpp` passes `test_pilots` and the maximisation swap.
- Skill: `interfaces/cpp.md` plus nine runnable C++ examples (compiled and run in the image by `check_assets.py --interface cpp`, 9/9; the Python examples still pass 9/9); `generation.skills validate --project`, `rosetta-mentions` and `skills-ref validate` clean; fresh-agent standalone review of the whole skill (both interfaces) found nothing; four C++ evals added (16 in all).
- Shared text: `SKILL.md` now has a C++ column in the interface table and neutral wording where it named Python. Verifying shared claims in C++ found one error that also affected Python and is corrected in `interfaces/asp.md`: a non-difference `&diff` is accepted until the first solve starts, not "while the program is added".

## Design

A submission is one C++ file with a class derived from `dcp::Model` ([cpp/dcp.h](cpp/cpp/dcp.h)): its constructor adds ASP text with `program(...)`, declares outputs (`output("x")` rebuilds a nested list from shown atoms or difference-logic variables; `output("x", reader)` returns any JSON, e.g. a 64-bit number) and one objective (`minimize_variable("v")`, `maximize_variable`, `minimize_cost()`, `maximize_cost()`). The driver ([cpp/driver.cpp](cpp/cpp/driver.cpp)) owns the clingo control, the theory, grounding, solving, the bound loop for variable objectives (the C API has no optimiser), nogood-based enumeration, incumbents and the protocol, as `clingo_dl_asp`'s runner does in Python.

## Toy-test table (18 instances, `run_toy_tests.py`)

| Round | Agent | Result |
|---|---|---|
| 1 | fresh subagent | 18/18 (`round-1/results.txt`) |
| 2 | fresh subagent, after notes for plain clingo and the proven-optimum loop were added | 18/18 (`round-2/results.txt`) |

Six of the seven problems need only plain clingo through the C++ API; the job shop uses the theory (ft06 optimum 55).

## Known gaps

- A pure-ASP model has no runnable C++ asset (plain clingo is one bullet in `cpp.md`), and `cpp.md` does not warn about a dangling `char const *` in a `Control` argument list built from a temporary string. Both were suggested by the testers; neither blocked a program.
- Grounding cannot be interrupted from the driver; an overrun is killed by the runner at `execution_timeout` (status `timeout`).
- A value computed inside the solver that overflows 32 bits is not caught; only literals in the program text are refused.
- The `clingo-dl` application and the Python interface are not part of this integration; the image holds the conda `clingo` / `clingo-dl` binaries unused, off `PATH`.
- `test_pilots` also fails for `pindakaas_rust` in this checkout, unrelated to clingo-dl.
