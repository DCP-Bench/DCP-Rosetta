# Job shop from a JSON file (scheduling)

**Problem:** jobs are sequences of (machine, duration) operations; machines run one operation at a time; minimise the makespan.
**Shows:** reading the data from a JSON file given as the first argument, facts built from it, tuple terms compared in a rule body (`(J,K) < (L,M)`), the minimising loop on a variable.
**Run:** `python3 model.py data.json`
**Expected:** `Valid: True`
