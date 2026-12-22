# Sources for `exact`

## Documentation

- <https://gitlab.com/nonfiction-software/exact>: source, `src/Exact.hpp` and the Python examples
- <https://pypi.org/project/exact/>: the package

## How the card was checked

The card was written to a fixed format and verified in a Linux container with Exact 2.2.1 on Python 3.12:

- signatures taken from the installed library (`dir()`, docstrings and `Exact.hpp`), not from memory;
- the minimal example run, printing the expected optimum;
- a scratch program using every listed API form run, and non-obvious semantics checked on tiny models by enumerating their solutions;
- each claim in *Efficient modelling* about what a construct becomes inside Exact checked against the installed library, and dropped when it could not be confirmed.

An earlier, longer version of this skill (worked examples, references, common issues) is in
release v2026.12.0 of the catalogue that publishes it.
