# Your own portfolio

**Problem:** choose 3 of 6 items under a weight limit, maximising value.
**Shows:** `parasol sso` with no selector (`--ai none`) and a static schedule of your choosing, one `<solver id>,<cores>` line per solver; `--output-solver` names the solver behind each result.
**Run:** `parasol sso --solver-config-mode discover --ai none --static-schedule portfolio.csv --static-runtime 0 --output-solver -p 2 model.mzn`
**Expected:** `_objective = 23`
**Expected:** `got status ==========`
