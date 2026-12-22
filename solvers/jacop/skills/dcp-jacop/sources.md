# Sources for `jacop`

## Documentation

- <https://javadoc.io/doc/org.jacop/jacop/>: the Javadoc
- <https://github.com/radsz/jacop>: source, the JaCoP guide and examples

## How the card was checked

The card was written to a fixed format and verified in a Linux container with JaCoP 4.10.0 on JDK 21:

- signatures taken from the installed library (`javap` and the Javadoc), not from memory;
- the minimal example run, printing the expected optimum;
- a scratch program using every listed API form compiled and run, and non-obvious semantics checked on tiny models by enumerating their solutions;
- each claim in *Efficient modelling* about what a construct becomes inside JaCoP checked against the installed library, and dropped when it could not be confirmed.

An earlier, longer version of this skill (worked examples, references, common issues) is in
release v2026.12.0 of the catalogue that publishes it.
