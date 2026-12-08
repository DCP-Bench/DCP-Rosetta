# All solutions and all optimal solutions (partitioned search)

**Problem:** every subset of 6 numbers that sums to 10, then every such subset with the fewest numbers.
**Shows:** enumeration by partitioning the search (fix a prefix by adding only its allowed transitions, avoid the decisions already found at the next step, re-solve), all optimal solutions by keeping only the parts whose optimum equals the overall optimum.
**Run:** `python model.py`
**Expected:** `Solutions: 3`
**Expected:** `Optimal solutions: 2 with 2 numbers`
