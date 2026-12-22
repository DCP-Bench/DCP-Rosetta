# Sources for `jump`

The documentation the card was written from is listed in the skill's router,
[skills/dcp-jump/SKILL.md](skills/dcp-jump/SKILL.md).

## How the card was checked

The card was written to a fixed format and verified in a Linux container with JuMP 1.32.0 and HiGHS.jl 1.26.0 on Julia 1.12.7:

- signatures taken from the installed library (the package documentation and `methods`), not from memory;
- the minimal example run, printing the expected optimum;
- a scratch program using every listed API form run, and non-obvious semantics checked on tiny models by enumerating their solutions;
- each claim in *Efficient modelling* about what a construct becomes inside HiGHS checked against the installed library, and dropped when it could not be confirmed.

An earlier, longer version of this skill (worked examples, references, common issues) is in
release v2026.12.0 of the catalogue that publishes it
(DCP-Bench/DCP-skills).
