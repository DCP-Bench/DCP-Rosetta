# Infeasible model

**Problem:** three pairwise different variables with a domain of two values.
**Shows:** infeasibility is a status line, not an error or an empty output.
**Run:** `minizinc --solver org.psp.parasol -p 4 model.mzn`
**Expected:** `=====UNSATISFIABLE=====`
