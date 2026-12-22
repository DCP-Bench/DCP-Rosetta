# Sources for `maxicp`

## Documentation

- <http://www.maxicp.org>: MaxiCP
- <https://github.com/aia-uclouvain/maxicp>: source and examples

## How the card was checked

The card was written to a fixed format and verified in a Linux container with MaxiCP 0.0.3 on JDK 21:

- signatures taken from the installed library (`javap` and the source), not from memory;
- the minimal example run, printing the expected optimum;
- a scratch program using every listed API form compiled and run, and non-obvious semantics checked on tiny models by enumerating their solutions;
- each claim in *Efficient modelling* about what a construct becomes inside MaxiCP checked against the installed library, and dropped when it could not be confirmed.

An earlier, longer version of this skill (worked examples, references, common issues) is in
release v2026.12.0 of the catalogue that publishes it.
