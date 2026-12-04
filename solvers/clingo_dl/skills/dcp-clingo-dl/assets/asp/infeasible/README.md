# Tasks that do not fit (infeasible)

**Problem:** two tasks of 4 and 3 time units on one machine with a deadline of 6.
**Shows:** a proven "no solution": no model is yielded and `SolveResult.unsatisfiable` is true; the contradiction is found by the difference-logic propagator, not by the rules.
**Run:** `python3 model.py`
**Expected:** `Models: 0`
**Expected:** `Unsatisfiable: True`
