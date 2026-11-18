# Sources for `parasol`

## Shared (SKILL.md)

Tested with Parasol 1.6.1 (upstream commit `f403e00`; `main` differs from it only in the README and CI files), MiniZinc 2.9.7, the portfolio's own solvers as installed in upstream's `parasol-challenge-eligible:1.6.1` image (Ubuntu 24.04), inside a container. The skill itself is unpinned.

Existing skills: none found for Parasol (`npx skills find parasol`, a search of the repository for `SKILL.md`). The standalone MiniZinc skill of this collection covers the language and Gecode; this one covers only what changes under Parasol.

- <https://github.com/Portfolio-Solver-Platform/parasol> — README (MIT): what Parasol is, the `sso` command, selectors, Parasol-e and Parasol-i, usage, static schedules
- <https://www.minizinc.org/challenge/2026/results/> — the Challenge result the README cites (silver, Open category)
- <https://github.com/Portfolio-Solver-Platform/ai-tools> — the selector training code the README cites
- <https://docs.minizinc.dev/en/stable/> — MiniZinc handbook: language, command line, solver configuration files

Verified by running (Parasol-e configuration, as an unprivileged user, no network):

- `minizinc --solver org.psp.parasol -p N model.mzn [data]` prints each improving solution as DZN, `_objective = v;` inside the block, `----------` after each, `==========` after the proof; `=====UNSATISFIABLE=====` on an infeasible model. A satisfaction model prints its first solution and exits without `==========`.
- The `output` item is not run (a model whose `output` prints other text still gets DZN). A variable declared with a defining expression (`var int: v = expr;`) is not printed, nor is `objective`; `:: add_to_output` prints the annotated variables, and once one variable carries it only annotated variables print.
- `-t`/`--time-limit 3000` did not stop a run (cut off by an outer `timeout` after 12 s); `-n` is rejected by the MiniZinc driver (`Unrecognized option`); `-a` is accepted and a satisfaction model still gives one solution; `--output-mode json` is rejected (`possible values: dzn`).
- `-p 1` logs `Too few cores are set. Using 2 cores`. The `ek1` schedule starts seven solvers of one core each, at 1 and at 8 cores.
- Invalid models (syntax error, undefined identifier, missing data) print `Error: ...` on stderr and exit with code 0, with no solution lines.
- Run from a directory without `static-schedules/ek1.csv`, the Parasol-e configuration logs `Portfolio solver failed, falling back to backup solver` and CP-SAT alone answers.
- `SIGTERM` to the `parasol sso` process left no solver process running 3 s later.
- Choco's launcher `fzn-choco.sh` calls `python3`; without it on `PATH` Choco's member exits (`python3: command not found`) and the others answer.
- Gurobi: `cannot load gurobi dll, specify --gurobi-dll` without the `solverDefaults` entry; `No Gurobi license found` with it and no licence. The licensed path is **unverified: needs a licence**.
- A float objective aborts CP-SAT's FlatZinc reader (`Check failed: float_objective_var == nullptr`).
- The solution assignments Parasol prints are valid data for `minizinc --solver gecode model.mzn data.dzn solution.dzn`, which then runs the `output` item.
- `parasol sso --ai none --static-schedule FILE --static-runtime 0 --output-solver` runs the schedule's solvers alone and names the one behind each result (`% NOTE: <solver> found objective N`).
- Example outputs in `assets/` match the checks in their READMEs (eight examples).

## Interface: minizinc

The command line, DZN output protocol, flag table and licence facts above belong to `interfaces/minizinc.md`; the portfolio idea, statuses, enumeration recipe and common issues to `SKILL.md`.
