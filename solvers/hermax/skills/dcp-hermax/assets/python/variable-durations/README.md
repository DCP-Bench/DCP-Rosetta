# Variable durations (variable-durations)

**Problem:** Task A normally takes 4 time units but can be sped up to 2 at a cost of 3 per unit; task B takes 3. They share one machine and must both finish by time 6. Minimise the cost.
**Shows:** `cumulative` with an `IntVar` duration next to a plain number, a cost on how much a duration was shortened.
**Run:** `python3 model.py`
**Expected:**
```
A runs 3
Cost: 3
```
