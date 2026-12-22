---
name: dcp-gurobi
description: Gurobi, a solver for linear, mixed-integer and indicator-constrained optimisation models (branch-and-cut), used from Python (gurobipy). Use when writing, debugging or explaining Gurobi (gurobipy) models, or when the user has chosen Gurobi from Python for an optimisation or feasibility problem.
license: Apache-2.0
compatibility: Python 3.10+ and gurobipy. The pip wheel runs under a size-limited licence without a key (2000 variables and 2000 constraints); larger models need a Gurobi licence.
metadata:
  domain: constraint-programming
  solver: gurobi
  solver-license: commercial
  paradigm: mip
  interfaces: "python"
---

# Gurobi

Gurobi solves linear, mixed-integer and indicator-constrained models by branch-and-cut. It is
used from Python through gurobipy.

| Interface | Install | Card |
|---|---|---|
| Python | `pip install gurobipy`: [install guide](https://support.gurobi.com/hc/en-us/articles/360044290292) | [interfaces/python.md](interfaces/python.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with Gurobi.

## Documentation

- <https://docs.gurobi.com/projects/optimizer/en/current/reference/python.html>: the Python API reference
- <https://docs.gurobi.com/projects/optimizer/en/current/reference/parameters.html>: parameters
- <https://pypi.org/project/gurobipy/>: the package and its size-limited licence
