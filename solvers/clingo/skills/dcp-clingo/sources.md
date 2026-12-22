# Sources for `clingo`

## Documentation

- <https://potassco.org/clingo/>: clingo
- <https://potassco.org/guide/>: the Potassco guide (language, options)
- <https://docs.potassco.org/clingo/python-api/current/>: the Python API

## How the card was checked

The card was written to a fixed format and verified in a Linux container with clingo 5.8.2 on Python 3.12:

- signatures taken from the installed library (the clingo command's output and the Python package), not from memory;
- the minimal example run, printing the expected optimum;
- a scratch program using every listed API form run, and non-obvious semantics checked on tiny models by enumerating their solutions;
- each claim in *Efficient modelling* about what a construct becomes inside clingo checked against the installed library, and dropped when it could not be confirmed.

An earlier, longer version of this skill (worked examples, references, common issues) is in
release v2026.12.0 of the catalogue that publishes it.
