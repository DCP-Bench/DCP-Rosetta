# Sources for `minizinc`

## Documentation

- <https://docs.minizinc.dev/>: the MiniZinc handbook and library reference
- <https://python.minizinc.dev/en/latest/>: minizinc-python

## How the card was checked

The card was written to a fixed format and verified in a Linux container with MiniZinc 2.9.3 (Gecode 6.3.0) and minizinc-python 0.10.0:

- signatures taken from the installed library (the library reference and flattening each form), not from memory;
- the minimal example run, printing the expected optimum;
- a scratch program using every listed API form run, and non-obvious semantics checked on tiny models by enumerating their solutions;
- each claim in *Efficient modelling* about what a construct becomes inside Gecode checked against the installed library, and dropped when it could not be confirmed.

An earlier, longer version of this skill (worked examples, references, common issues) is in
release v2026.12.0 of the catalogue that publishes it.
