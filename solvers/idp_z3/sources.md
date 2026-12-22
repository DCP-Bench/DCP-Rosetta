# Sources for `idp-z3`

The documentation the card was written from is listed in the skill's router,
[skills/dcp-idp-z3/SKILL.md](skills/dcp-idp-z3/SKILL.md).

## How the card was checked

The card was written to a fixed format and verified in a Linux container with idp-engine 0.12.1 (with z3-solver 4.11.2.0) on Python 3.12:

- signatures taken from the installed library (the documentation and runs of each form), not from memory;
- the minimal example run, printing the expected optimum;
- a scratch program using every listed API form run, and non-obvious semantics checked on tiny models by enumerating their solutions;
- each claim in *Efficient modelling* about what a construct becomes inside IDP-Z3 checked against the installed library, and dropped when it could not be confirmed.

An earlier, longer version of this skill (worked examples, references, common issues) is in
release v2026.12.0 of the catalogue that publishes it
(DCP-Bench/DCP-skills).
