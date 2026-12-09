# All optimal solutions

**Problem:** 2 of 4 tasks at least cost; the cost-1 tasks tie.
**Shows:** `-a` and `-n` do not enumerate on Parasol, so the proof (Parasol) and the enumeration (Gecode over the model with `constraint objective = <optimum>;` and `solve satisfy;`) are separate steps.
**Run:** `sh run.sh`
**Expected:** `optimum: 2`
**Expected:** `optimal solutions: 3`
