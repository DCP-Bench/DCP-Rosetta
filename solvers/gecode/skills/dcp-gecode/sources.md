# Sources for `gecode`

## Documentation

- <https://www.gecode.org/doc/6.2.0/reference/>: the reference
- <https://www.gecode.org/doc-latest/MPG.pdf>: Modeling and Programming with Gecode
- <https://github.com/Gecode/gecode>: source and examples

## How the card was checked

The card was written to a fixed format and verified in a Linux container with Gecode 6.2.0 and g++ 12.2:

- signatures taken from the installed library (the 6.2.0 headers), not from memory;
- the minimal example run, printing the expected optimum;
- a scratch program using every listed API form run, and non-obvious semantics checked on tiny models by enumerating their solutions;
- each claim in *Efficient modelling* about what a construct becomes inside Gecode checked against the installed library, and dropped when it could not be confirmed.

An earlier, longer version of this skill (worked examples, references, common issues) is in
release v2026.12.0 of the catalogue that publishes it.
