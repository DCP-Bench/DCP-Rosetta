# Permutation flow shop (scheduling on several machines, minimise the makespan)

**Problem:** order 4 jobs through 3 machines, minimising the makespan.
**Shows:** one resource variable per machine in a Python list, earliest-start dispatching, effects composed from the old state, `dp.max` costs with `FOperator.Max`, a per-machine remaining-work bound folded with `dp.max`.
**Run:** `python model.py`
**Expected:** `Objective: 22`
