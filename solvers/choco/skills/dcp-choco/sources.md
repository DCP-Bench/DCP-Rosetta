# Sources for `choco`

## Documentation

- <https://choco-solver.org/docs/>: modelling, the constraint catalogue, search
- <https://github.com/chocoteam/choco-solver>: Java source; signatures read from the 6.0.1 sources jar on Maven Central
- <https://pychoco.readthedocs.io/en/latest/> and <https://github.com/chocoteam/pychoco>: pychoco reference and source

## How the cards were checked

Each card was written to a fixed format and verified in a Linux container with the tested versions
(Java: choco-solver 6.0.1 on JDK 21; Python: pychoco 0.2.1 on Python 3.12):

- signatures taken from the installed library (the Java sources jar; Python `dir()` and docstrings), not from memory;
- the minimal example run, printing the expected optimum;
- a scratch program using every listed API form compiled and run, and non-obvious semantics (posting, reification, index base) checked on tiny models by enumerating their solutions;
- each claim in *Efficient modelling* about what a construct becomes inside the solver checked against the installed library, and dropped when it could not be confirmed.

An earlier, longer version of this skill (worked examples, references, common issues) is in
release v2026.12.0 of the catalogue that publishes it.
