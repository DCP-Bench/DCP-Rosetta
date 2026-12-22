# Sources for `exact`

The documentation the card was written from is listed in the skill's router,
[skills/dcp-exact/SKILL.md](skills/dcp-exact/SKILL.md).

## How the card was checked

The card was written to a fixed format and verified in a Linux container with Exact 2.2.1 on Python 3.12:

- signatures taken from the installed library (`dir()`, docstrings and `Exact.hpp`), not from memory;
- the minimal example run, printing the expected optimum;
- a scratch program using every listed API form run, and non-obvious semantics checked on tiny models by enumerating their solutions;
- each claim in *Efficient modelling* about what a construct becomes inside Exact checked against the installed library, and dropped when it could not be confirmed.

## Integration note: improving solutions of `toOptimum` (found 2026-11-24, while adding incumbents to exact)

Undocumented; read from Exact's source (`interface/IntProg.cpp`) and checked on random minimise and maximise models with offsets
and repeated terms. `toOptimum` runs its whole loop in C++ without a callback and holds the GIL. With `verbosity` 1 it logs
`c bounds UB >= LB @ SECONDS` each time a bound moves (C stdio, block-buffered unless stdout is line-buffered). UB is on Exact's
internal scale: the minimised objective plus a flag variable's weight, 1 + sum(|c| * (ub - lb)) over the objective's terms, which
`toOptimum` adds. The exact_python runner reads its incumbents from these lines; its readiness checks `incumbents` and
`incumbents_maximize` catch a change of either at the next upgrade.

An earlier, longer version of this skill (worked examples, references, common issues) is in
release v2026.12.0 of the catalogue that publishes it
(DCP-Bench/DCP-skills).
