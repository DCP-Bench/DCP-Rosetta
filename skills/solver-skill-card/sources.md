# Sources for `solver-skill-card`

Documentation this skill and its reference cards were written from. Add an entry
whenever a claim here comes from a specific page or version.

- <https://agentskills.io/specification> — accessed: 2026-11-19, via `skills/solver-setup/references/skill-standard.md`
- Repository `evaluation/check.py` at the commit this skill was added — purpose: how the card experiments were judged (3 instances, 5 solutions, 60 s per instance)
- Card experiments on DCP-Bench (Haiku modellers, blind, single shot, 20 problems, 12 solvers, 2026-11-19 to 2026-11-23) — purpose: the evidence paragraph and the budget and shrinking rules
- Official documentation and installed libraries, one per card (the cards now live in `solvers/*/skills/*/interfaces/`); every listed form was also run in the solver's evaluation image:
  - CPMpy 1.0.0 — <https://cpmpy.readthedocs.io/>
  - ECLiPSe — <https://eclipseclp.org/doc/>
  - Exact — <https://gitlab.com/nonfiction-software/exact>
  - Gecode 6.3 — <https://www.gecode.org/doc-latest/reference/>
  - Hermax — <https://hermax.readthedocs.io/en/latest/>
  - IDP-Z3 — <https://docs.idp-z3.be/>
  - MaxiCP — <http://www.maxicp.org>
  - MiniZinc — <https://docs.minizinc.dev/>
  - Paramita — <https://codeberg.org/paramita/paramita-plugins>
  - Picat — <https://picat-lang.org/>
  - Pumpkin 0.5.0 — <https://docs.rs/pumpkin-solver/0.5.0/pumpkin_solver/>
  - PySCIPOpt 6.3.0 — <https://pyscipopt.readthedocs.io/>

## Efficient modelling sections
- Written per solver from its diagnosed slow or failing models (Haiku modellers with 2 test runs, r19) and the idioms of its accepted Rosetta models, in the format piloted on CPMpy (correct first, then fast for the engine; closing line against tuning to the test instances). Every construct was run in the solver's evaluation image; every claim about what a construct becomes inside the engine was checked against the installed library and rewritten or dropped when unconfirmed; then random audits and a read-through for clarity, with recurring faults fixed in all 33. Test (Haiku modellers, 2 test runs, 6 solvers: Choco, SWI-Prolog, Clingo, PuLP, Python-MIP, IDP-Z3; 12 problems each, mostly earlier time-outs; 2 replicates; time-outs re-run at idle load): with the section 58/144 accepted, without 56/144 (9 problems better, 7 worse, sign test p = 0.80). Modellers adopt it (Choco search strategy in 14/24 models vs 0, PuLP explicit variable bounds 8/24 vs 1-2, Clingo `#count` 9 vs 4); no harm seen. Per-solver evidence: `references/modelling-evidence/`.
