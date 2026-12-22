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
| Python | `pip install gurobipy`; without a licence it runs size-limited, larger models need a Gurobi licence (a `gurobi.lic` file, found through `GRB_LICENSE_FILE` or a default location) | [interfaces/python.md](interfaces/python.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with Gurobi.
