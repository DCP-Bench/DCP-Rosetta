# Data file

**Problem:** balance 6 jobs over 2 machines (total 26, so the busiest machine carries at least 13).
**Shows:** the data file follows the model on the command line; both are read by every solver of the portfolio.
**Run:** `minizinc --solver org.psp.parasol -p 4 model.mzn data.dzn`
**Expected:** `_objective = 13`
**Expected:** `==========`
