# Every order of three tasks (all solutions)

**Problem:** three tasks on one machine, a before c; list every possible order.
**Shows:** enumeration with `Control(["0"])`: one model per answer set (the order atoms), each with one assignment; a circular order is pruned by the theory, not by a rule.
**Run:** `python3 model.py`
**Expected:** `Orders: 3`
**Expected:** `Exhausted: True`
