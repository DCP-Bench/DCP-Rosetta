# Single machine makespan (minimise)

**Problem:** three tasks with release times on one machine; minimise the finishing time of the last one.
**Shows:** minimising a difference-logic variable with a loop: solve, read the variable with `lookup_symbol` and `get_value`, ground a strictly better bound, repeat until unsatisfiable.
**Run:** `python3 model.py`
**Expected:** `Makespan: 9`
