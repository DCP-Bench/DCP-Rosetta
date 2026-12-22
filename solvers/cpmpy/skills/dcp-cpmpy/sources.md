# Sources for `cpmpy`

## Documentation

- <https://cpmpy.readthedocs.io/en/latest/>: models, variables, global constraints, solver interface, OR-Tools backend
- <https://github.com/CPMpy/cpmpy>: source and README (installation, extras)
- <https://github.com/CPMpy/cpmpy/tree/master/examples>: the official examples

## How the card was checked

The card was written to a fixed format and verified in a Linux container with CPMpy 1.1.1,
OR-Tools 9.15 and Python 3.12:

- signatures taken from the installed library (`dir()` and docstrings), not from memory;
- the minimal example run, printing the expected optimum;
- a scratch program using every listed API form run, and non-obvious semantics checked on tiny models by enumerating their solutions;
- each claim in *Efficient modelling* about what a construct becomes inside OR-Tools CP-SAT checked against the installed library, and dropped when it could not be confirmed.

An earlier, longer version of this skill (worked examples, references, common issues) is in
release v2026.12.0 of the catalogue that publishes it.
