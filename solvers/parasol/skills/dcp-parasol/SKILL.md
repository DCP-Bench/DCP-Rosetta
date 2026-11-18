---
name: dcp-parasol
description: Parasol, a multi-threaded portfolio executor for MiniZinc (Portfolio Solver Platform, written in Rust). It compiles a MiniZinc model for several solvers (OR-Tools CP-SAT, Gurobi, Picat, Yuck, Pumpkin, Dexter, Choco, Gecode, Chuffed) and runs them side by side; Parasol-e is its MiniZinc Challenge 2026 configuration. Use when running, configuring or debugging MiniZinc models on Parasol or Parasol-e (`minizinc --solver org.psp.parasol`, `parasol sso`).
license: Apache-2.0
compatibility: Linux only. Parasol 1.6.1 (MIT) with MiniZinc 2.9.7, normally as upstream's Docker image; Gurobi, one member of the portfolio, needs its own licence (without it that member fails to start and the others run on)
metadata:
  domain: constraint-programming
  solver: parasol
  paradigm: cp
  interfaces: "minizinc"
---

# Parasol and Parasol-e

Parasol does not model or search itself. It is a *universal portfolio executor*: it flattens
your MiniZinc model once per solver, runs the chosen solvers in parallel, each on its share of
the cores, and prints the best answers as they arrive. Which solvers run, and on how many
cores, comes from a static schedule and a *portfolio selector* (`--ai`). Keep one idea in
mind: **you write plain MiniZinc, and any solver of the portfolio may be the one that answers**,
so a model must be correct for all of them and cannot lean on one solver's search annotations.

**Parasol-e** is the configuration submitted to the MiniZinc Challenge 2026 (Open category,
silver) with prize-eligible solvers only: the `svc-ek1` selector, and a 7-solver schedule of one core
each (CP-SAT, Dexter, Pumpkin, Choco, Gurobi, Picat, Yuck), built for 8 cores. Parasol-i adds
the organisers' Chuffed and Gecode.

## Pick an interface

| | MiniZinc |
|---|---|
| Read | [interfaces/minizinc.md](interfaces/minizinc.md) |
| Run it as | `minizinc --solver org.psp.parasol` or `parasol sso` |
| Search annotations | accepted, honoured only by the solvers that support them |
| Enumeration (`-a`, `-n`) | not supported |

Parasol only has this one binding: the model is a MiniZinc `.mzn` file.

## Contents
- [Modelling](#modelling)
- [Solving](#solving)
- [All solutions](#all-solutions)
- [Common issues](#common-issues)
- [Further reading](#further-reading)

## Modelling

The language is MiniZinc: [language specification](https://docs.minizinc.dev/en/stable/spec.html) ·
[global constraints](https://docs.minizinc.dev/en/stable/lib-globals.html). Rules that matter
for a portfolio:

- Use the standard library's globals (`include "globals.mzn";`). Each solver gets the version
  the library decomposes for it, so one model serves all of them.
- Keep the objective integer. A float objective crashes CP-SAT's FlatZinc reader
  (`Check failed: float_objective_var == nullptr`), and few members take floats at all.
- Bound every `var`; an unbounded integer gets a solver-dependent range.
- Search annotations steer only some members; do not rely on them for correctness or speed.
- Parasol prints **decision variables**, never the `output` item (see [Solving](#solving)):
  name each result variable, and expect a variable defined with `=` in its declaration
  (`var int: total = sum(x);`) not to appear.

## Solving

Parasol prints every improving solution as DZN, in the order found, then a verdict:

| You see | Meaning |
|---|---|
| `x = 3;` `a = [1, 2];` lines then `----------` | a solution; for an optimisation, an improving one |
| `_objective = 15;` in the solution block | the solve expression's value on that solution, in the model's own direction |
| `==========` after the last solution | optimum proven (a satisfaction model prints none: it stops at its first solution) |
| `=====UNSATISFIABLE=====` | proven infeasible |
| solutions, no `==========`, process ended by you | time ran out; the last solution is the best found, unproven |
| nothing on stdout, `Error: ...` on stderr, exit code 0 | the model is invalid |

- **No time limit.** MiniZinc's `-t`/`--time-limit` is ignored and Parasol never gives up: end it
  yourself (`timeout`, or `SIGTERM` to its process group, which also stops every solver it started).
- **Cores.** `-p N` is the cores Parasol may use; the container or machine must really have them,
  since solvers that find too few cores share them. Parasol-e is designed for 8.
- `-a` is accepted and ignored, `-n` is rejected, `--output-mode` accepts only `dzn`.

Options and the `parasol sso` flags: [interfaces/minizinc.md](interfaces/minizinc.md#solving).

## All solutions

Parasol reports one solution of a satisfaction model and cannot enumerate. To list all
solutions, or all *optimal* ones, let Parasol prove the optimum, then enumerate with a solver
that can: pin the objective with `constraint objective = <optimum>;`, change the solve item to
`solve satisfy;` and run `minizinc --solver gecode -a`. Runnable:
[assets/minizinc/all-optimal](assets/minizinc/all-optimal/README.md).

## Common issues

| Problem | Likely cause | Fix |
|---|---|---|
| `Error: ...` on stderr, exit code 0, no solution | invalid model or missing data (Parasol never returns a failing exit code for it) | read stderr; test the model alone with `minizinc --solver gecode model.mzn` |
| `Portfolio solver failed, falling back to backup solver` on stderr, and only CP-SAT answers | the Parasol-e configuration finds `static-schedules/ek1.csv` relative to the working directory | run from the directory that holds `static-schedules/` (`/app` in upstream's image) |
| runs far past `-t` | the time limit is not forwarded | [Solving](#solving) |
| `output` item text never appears; a variable is missing | Parasol prints DZN of decision variables only | declare results as variables without a defining `=`, or annotate with `:: add_to_output` (then only annotated variables print) |
| `Failed to load solver cache. Falling back to discovery` | no `parasol/cache.json` in the user's cache directory | harmless; `parasol build-solver-cache` once makes starts faster |
| `Too few cores are set. Using 2 cores` | `-p 1` | Parasol raises it to 2 |
| `python3: command not found` from `fzn-choco.sh` | Choco's launcher needs `python3` on `PATH` | install or expose Python 3; that member fails, the others run |
| `No Gurobi license found` / `cannot load gurobi dll, specify --gurobi-dll` | Gurobi's member has no licence, or MiniZinc cannot find `libgurobi.so` | licence: [interfaces/minizinc.md](interfaces/minizinc.md#solvers-and-licences); without it Gurobi is simply absent |
| `Check failed: float_objective_var == nullptr` | float objective reached CP-SAT | use an integer objective |

## Further reading

- Parasol: [github.com/Portfolio-Solver-Platform/parasol](https://github.com/Portfolio-Solver-Platform/parasol) (README: configurations, selectors, static schedules)
- MiniZinc Challenge 2026 results: [minizinc.org/challenge/2026/results](https://www.minizinc.org/challenge/2026/results/)
- MiniZinc handbook: [docs.minizinc.dev](https://docs.minizinc.dev/en/stable/)
- Selector training code: [Portfolio-Solver-Platform/ai-tools](https://github.com/Portfolio-Solver-Platform/ai-tools)
- Examples: the `assets/` folder; each subfolder is one pattern, runnable on its own.
