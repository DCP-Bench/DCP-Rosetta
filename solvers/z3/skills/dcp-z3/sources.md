# Sources for `z3`

## Documentation

- <https://microsoft.github.io/z3guide/>: the Z3 guide (arithmetic, optimisation)
- <https://z3prover.github.io/api/html/namespacez3py.html>: the Python API
- <https://github.com/Z3Prover/z3>: source

## How the card was checked

The card was written to a fixed format and verified in a Linux container with z3-solver 5.1.0.0 (Z3 5.1.0) on Python 3.12:

- signatures taken from the installed library (`dir()` and docstrings), not from memory;
- the minimal example run, printing the expected optimum;
- a scratch program using every listed API form run, and non-obvious semantics checked on tiny models by enumerating their solutions;
- each claim in *Efficient modelling* about what a construct becomes inside Z3 checked against the installed library, and dropped when it could not be confirmed.

An earlier, longer version of this skill (worked examples, references, common issues) is in
release v2026.12.0 of the catalogue that publishes it.
