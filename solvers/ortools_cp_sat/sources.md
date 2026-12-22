# Sources for `ortools-cp-sat`

The documentation the cards were written from is listed in the skill's router,
[skills/dcp-ortools-cp-sat/SKILL.md](skills/dcp-ortools-cp-sat/SKILL.md).

## How the cards were checked

Each card was written to a fixed format and verified in a Linux container with OR-Tools 9.15 (C++ binary archive with g++ 12.2; Python package on Python 3.12):

- signatures taken from the installed library (the C++ headers; Python `dir()` and docstrings), not from memory;
- the minimal example run, printing the expected optimum;
- a scratch program using every listed API form compiled and run, and non-obvious semantics checked on tiny models by enumerating their solutions;
- each claim in *Efficient modelling* about what a construct becomes inside OR-Tools CP-SAT checked against the installed library, and dropped when it could not be confirmed.

An earlier, longer version of this skill (worked examples, references, common issues) is in
release v2026.12.0 of the catalogue that publishes it
(DCP-Bench/DCP-skills).
