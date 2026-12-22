# Sources for `chuffed`

The documentation the card was written from is listed in the skill's router,
[skills/dcp-chuffed/SKILL.md](skills/dcp-chuffed/SKILL.md).

## How the card was checked

The card was written to a fixed format and verified in a Linux container with Chuffed 0.14.0, g++ 12.2, CMake 3.25:

- signatures taken from the installed library (the 0.14.0 headers), not from memory;
- the minimal example run, printing the expected optimum;
- a scratch program using every listed API form run, and non-obvious semantics checked on tiny models by enumerating their solutions;
- each claim in *Efficient modelling* about what a construct becomes inside Chuffed checked against the installed library, and dropped when it could not be confirmed.

An earlier, longer version of this skill (worked examples, references, common issues) is in
release v2026.12.0 of the catalogue that publishes it
(DCP-Bench/DCP-skills).
