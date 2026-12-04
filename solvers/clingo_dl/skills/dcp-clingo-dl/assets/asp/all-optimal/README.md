# Every optimal order (all optimal solutions)

**Problem:** three tasks with release times on one machine; list every order that gives the minimal makespan.
**Shows:** proving the optimum with the bound loop, then pinning it with retractable bounds (`#external`, `assign_external`) and enumerating the answer sets with `models = 0`. A bound grounded without an external could not be removed again.
**Run:** `python3 model.py`
**Expected:** `Makespan: 7`
**Expected:** `Optimal orders: 2`
