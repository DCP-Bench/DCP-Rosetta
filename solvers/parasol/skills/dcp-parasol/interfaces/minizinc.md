# Parasol with MiniZinc

A model is a MiniZinc `.mzn` file, optionally with a `.dzn` data file. Parasol is run either as a
MiniZinc solver (`minizinc --solver org.psp.parasol`) or directly (`parasol sso`). The portfolio idea,
the output protocol and the enumeration recipe are shared: [SKILL.md](../SKILL.md).

## Install

The easiest route is upstream's Docker image, which holds Parasol, MiniZinc and every solver of the
portfolio. Parasol-e is the `parasol-challenge-eligible` image, Parasol-i the `parasol-challenge-ineligible` one:

```bash
docker pull ghcr.io/portfolio-solver-platform/parasol-challenge-eligible:1.6.1   # Parasol-e
docker run --rm -v "$PWD":/w ghcr.io/portfolio-solver-platform/parasol-challenge-eligible:1.6.1 \
    minizinc --solver org.psp.parasol -p 4 /w/model.mzn
```

Keep the image's working directory (`/app`) and give the model by absolute path: Parasol-e's schedule file is
found relative to the working directory, and from anywhere else the portfolio fails at startup and falls back
to CP-SAT alone (`Portfolio solver failed, falling back to backup solver` on stderr).

Outside Docker (Linux, `minizinc` on `PATH` with the portfolio's solvers installed as MiniZinc solvers):
build with `cargo build --release`, copy `minizinc/solvers/parasol-challenge-eligible.msc.template` (Parasol-e)
or `parasol.msc.template` (default configuration) to `~/.minizinc/solvers/parasol.msc`, replace `${EXE_PATH}`
with the binary's path, and put `fzn2feat` (from [mzn2feat](https://github.com/CP-Unibo/mzn2feat)) on `PATH`
when a selector is used. The Parasol-e template reads `static-schedules/ek1.csv` relative to the working
directory (`/app` in the image): run from where that folder is, or edit the template's path.

```bash
minizinc --solvers | grep -i parasol    # parasol 1.0 (org.psp.parasol, portfolio)
parasol sso --help                      # Parasol's own flags
```

Details: [README](https://github.com/Portfolio-Solver-Platform/parasol#usage)

## Quick start

```bash
minizinc --solver org.psp.parasol -p 4 model.mzn data.dzn
```

```text
pick = [true, false, false, true, true, false];
_objective = 3;
----------
==========
```

The data file is positional, after the model. An optimisation prints each improving solution in turn;
the last one before `==========` is optimal. Programmatic use is a subprocess that reads that stream:
[assets/minizinc/python-driver](../assets/minizinc/python-driver/README.md).

## Options

| Flag | Effect |
|---|---|
| `-p N`, `--parallel N` | cores Parasol may use (Parasol's default is 2, and a smaller `N` becomes 2) |
| `-i`, `-f` | accepted; Parasol always prints intermediate solutions and searches freely |
| `-a` | accepted and ignored; `-n` is rejected by the MiniZinc driver |
| `-t`, `--time-limit` | **ignored**: end Parasol yourself ([SKILL.md](../SKILL.md#solving)) |
| `--output-mode` | only `dzn` |

`parasol sso [flags] model.mzn [data.dzn]` takes these as well, plus:

| Flag | Effect |
|---|---|
| `--ai KIND` | selector: `none` (static schedule only), `simple` (default: one core each for the first solvers it knows), `command-line`, `svc-k1` (Parasol-i), `svc-ek1` (Parasol-e) |
| `--static-schedule FILE` `--static-runtime S` | CSV of `<solver id>,<cores>` lines run first, for at least `S` seconds before the selector's portfolio replaces them (give both; `0` hands over at once) |
| `--timeout-schedule FILE` `--feature-timeout S` | schedule to run when feature extraction takes longer than `S` seconds |
| `--restart-interval S` | seconds between restarts that share the best objective bound (effectively off in Parasol-e) |
| `--backup-solver` | fall back to CP-SAT when the orchestrator fails |
| `--pin-solvers IDS` | pin the listed solvers (comma-separated ids) to dedicated cores |
| `--enforce-memory` | kill solvers near the system memory limit |
| `--output-solver`, `--output-time` | add `% NOTE: <solver> found objective N` and `% time elapsed:` comment lines |
| `--solver-config-mode cache\|discover` | read the solver list from `parasol/cache.json` (fast) or ask MiniZinc |
| `--verbosity quiet\|error\|warning\|info` | log level on stderr; `info` shows compilation and scheduling |

Full list and the selector interface: [README](https://github.com/Portfolio-Solver-Platform/parasol#using-your-own-portfolio-selector).

## Solvers and licences

Solver ids are those of `minizinc --solvers`: `cp-sat`, `org.minizinc.mip.gurobi`, `org.picat-lang.picat`,
`yuck`, `nl.tudelft.algorithmics.pumpkin`, `dexter`, `org.choco.choco`, `org.gecode.gecode`, `org.chuffed.chuffed`,
`solutions.huub`, `org.minizinc.mip.scip`, `org.minizinc.mip.highs`. A schedule file names them.

Gurobi is the only licensed member. MiniZinc must find its library (`--gurobi-dll <path to libgurobi.so>`, set in the `solverDefaults` of
MiniZinc's `Preferences.json`; upstream's image keeps it at `/opt/gurobi/lib/libgurobi.so`), and Gurobi its licence (`GRB_LICENSE_FILE`, or
`/opt/gurobi/gurobi.lic` as upstream's Dockerfile expects). Without a licence the member prints
`No Gurobi license found` on stderr and the portfolio goes on without it. CPLEX and Xpress join only
when you supply them to upstream's Dockerfile.

## Reading the output

Each solution is a block of DZN statements, `name = value;`, ended by `----------`. Arrays of one
dimension print as `[1, 2, 3]`, of two as `[| 1, 2 | 3, 4 |]` over several lines, Booleans as
`true`/`false`. An optimisation's block holds `_objective = v;`. Only variables without a defining
expression appear, and the `output` item is never run: to see a derived value, declare it as a variable and
constrain it (`var 0..99: total; constraint total = sum(x);`) instead of `var int: total = sum(x);`.

To print through the `output` item, give MiniZinc the final solution as data and solve again: the
assignments are valid `.dzn` input (drop the `_objective` line), and every variable they fix leaves
nothing to search:

```bash
minizinc --solver gecode model.mzn data.dzn solution.dzn
```

## Solving

An invalid model, missing data or an unusable solver is a message on stderr with exit code 0; test with
`minizinc --solver gecode model.mzn data.dzn` to get MiniZinc's own diagnosis. A time limit is yours to
enforce, over the whole process group (`start_new_session=True` and `os.killpg` in Python):
[assets/minizinc/python-driver](../assets/minizinc/python-driver/README.md). `SIGTERM` stops Parasol and
every solver it started. A satisfaction model stops by itself at its first solution; an optimisation runs
until a member proves the optimum.

Your own portfolio, with no selector: [assets/minizinc/custom-portfolio](../assets/minizinc/custom-portfolio/README.md).

## All solutions

Not supported. [Recipe](../SKILL.md#all-solutions), runnable in
[assets/minizinc/all-optimal](../assets/minizinc/all-optimal/README.md).

## Further reading

- [Parasol README](https://github.com/Portfolio-Solver-Platform/parasol) · [static schedules](https://github.com/Portfolio-Solver-Platform/parasol/tree/main/static-schedules) (`ek1.csv` is Parasol-e's)
- [MiniZinc command line](https://docs.minizinc.dev/en/stable/command_line.html) · [solver configuration files](https://docs.minizinc.dev/en/stable/fzn-spec.html#solver-configuration-files)
