# Minimise two integers (docplex.cp)

Two integers in 0..10 with `x + y >= 7`, minimising `2x + 3y`. The optimum is `x = 7`, `y = 0`,
objective 14.

Run it with the `docplex` and `cplex` packages installed (see
[the Python interface](../../../interfaces/python.md)). `python model.py` solves it and prints
the status, the values and the objective.

**Run:** `python3 model.py`
**Expected:** `Optimal`
**Expected:** `x = 7 y = 0 objective = 14`
