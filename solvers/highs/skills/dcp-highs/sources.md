# Sources for `highs`

## Documentation

- <https://ergo-code.github.io/HiGHS/>: documentation
- <https://github.com/ERGO-Code/HiGHS>: source, the C++ API (`highs/Highs.h`) and examples

## How the card was checked

The card was written to a fixed format and verified in a Linux container with HiGHS 1.15.1 built from source:

- signatures taken from the installed library (the 1.15.1 headers), not from memory;
- the minimal example run, printing the expected optimum;
- a scratch program using every listed API form run, and non-obvious semantics checked on tiny models by enumerating their solutions;
- each claim in *Efficient modelling* about what a construct becomes inside HiGHS checked against the installed library, and dropped when it could not be confirmed.

An earlier, longer version of this skill (worked examples, references, common issues) is in
release v2026.12.0 of the catalogue that publishes it.
