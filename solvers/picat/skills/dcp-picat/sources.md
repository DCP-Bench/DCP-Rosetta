# Sources for `picat`

## Documentation

- <https://picat-lang.org/download/picat_guide_html/picat_guide.html>: the user's guide
- <https://picat-lang.org/modules.html>: the modules

## How the card was checked

The card was written to a fixed format and verified in a Linux container with Picat 3.9#12:

- signatures taken from the installed library (the guide and runs of each predicate), not from memory;
- the minimal example run, printing the expected optimum;
- a scratch program using every listed API form run, and non-obvious semantics checked on tiny models by enumerating their solutions;
- each claim in *Efficient modelling* about what a construct becomes inside Picat checked against the installed library, and dropped when it could not be confirmed.

An earlier, longer version of this skill (worked examples, references, common issues) is in
release v2026.12.0 of the catalogue that publishes it.
