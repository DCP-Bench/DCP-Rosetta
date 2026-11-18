# Minimum vertex cover (minimise)

**Problem:** the fewest nodes of a 6-node graph touching every edge.
**Shows:** `solve minimize`, Parasol's output of the decision variables only (`pick`; `size` is defined by an expression, so it is not printed) and the `_objective` line carrying the objective.
**Run:** `minizinc --solver org.psp.parasol -p 4 model.mzn`
**Expected:** `_objective = 3`
**Expected:** `==========`
