# Sources for `pycsp3`

The documentation the card was written from is listed in the skill's router,
[skills/dcp-pycsp3/SKILL.md](skills/dcp-pycsp3/SKILL.md).

## How the card was checked

The card was written to a fixed format and verified in a Linux container with pycsp3 2.6.1 (ACE 2.6) on Python 3.12 with OpenJDK 17:

- signatures taken from the installed library (`dir()`, docstrings and the generated XCSP3), not from memory;
- the minimal example run, printing the expected optimum;
- a scratch program using every listed API form run, and non-obvious semantics checked on tiny models by enumerating their solutions;
- each claim in *Efficient modelling* about what a construct becomes inside ACE checked against the installed library, and dropped when it could not be confirmed.

An earlier, longer version of this skill (worked examples, references, common issues) is in
release v2026.12.0 of the catalogue that publishes it
(DCP-Bench/DCP-skills).
