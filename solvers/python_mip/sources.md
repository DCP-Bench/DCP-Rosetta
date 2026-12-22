# Sources for `python-mip`

The documentation the card was written from is listed in the skill's router,
[skills/dcp-python-mip/SKILL.md](skills/dcp-python-mip/SKILL.md).

## How the card was checked

The card was written to a fixed format and verified in a Linux container with mip 2.0.0 (cbcbox 2.935) on Python 3.12:

- signatures taken from the installed library (`dir()` and docstrings), not from memory;
- the minimal example run, printing the expected optimum;
- a scratch program using every listed API form run, and non-obvious semantics checked on tiny models by enumerating their solutions;
- each claim in *Efficient modelling* about what a construct becomes inside CBC checked against the installed library, and dropped when it could not be confirmed.

## Integration note: no incumbent stream

With mip 2.0.0 and CBC:

- No incumbent stream (checked 2026-11-24, for the runner's `incumbent` records): `mip.IncumbentUpdater` is defined but `mip/cbc.py` never registers it (its `cbc_inc_callback` is an empty, unregistered stub; `Model` has no `incumbent_updater`). Setting `store_search_progress_log = True`, or registering a cffi callback with `cbclib.Cbc_addIncCallback` / `Cbc_addProgrCallback`, makes `Cbc_solve` die with SIGSEGV in this CBC build; a ctypes callback registered with `Cbc_addIncCallback` does not crash but is never called (a 35-binary knapsack whose log shows solutions 339 and then 334). The verbose log flushes a `★` row for each new solution (feasibility pump `BestSol`, branch and bound `BestSol`, in CBC's terms without the objective's constant), but writes values with six significant digits (`3.94376e+07`), so it gives no exact objective.

An earlier, longer version of this skill (worked examples, references, common issues) is in
release v2026.12.0 of the catalogue that publishes it
(DCP-Bench/DCP-skills).
