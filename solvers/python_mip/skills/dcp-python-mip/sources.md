# Sources for `python-mip`

## Documentation

- <https://python-mip.readthedocs.io/en/latest/>: documentation and classes
- <https://github.com/coin-or/python-mip>: source

## How the card was checked

The card was written to a fixed format and verified in a Linux container with mip 2.0.0 (cbcbox 2.935) on Python 3.12:

- signatures taken from the installed library (`dir()` and docstrings), not from memory;
- the minimal example run, printing the expected optimum;
- a scratch program using every listed API form run, and non-obvious semantics checked on tiny models by enumerating their solutions;
- each claim in *Efficient modelling* about what a construct becomes inside CBC checked against the installed library, and dropped when it could not be confirmed.

An earlier, longer version of this skill (worked examples, references, common issues) is in
release v2026.12.0 of the catalogue that publishes it.
