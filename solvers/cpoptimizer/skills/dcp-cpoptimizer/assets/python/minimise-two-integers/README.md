# Minimise two integers (docplex.cp)

Two integers in 0..10 with `x + y >= 7`, minimising `2x + 3y`. The optimum is `x = 7`, `y = 0`,
objective 14.

Run it with the `docplex` and `cplex` packages installed (see
[the Python interface](../../../interfaces/python.md)). `model.py` defines `make_model()`, which
returns the model and its declared outputs; the snippet at the end of the interface page
prints the solution.
