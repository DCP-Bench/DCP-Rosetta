---
name: dcp-cpmpy
description: CPMpy is a Python constraint modelling library for constraint programming and optimisation, solved by OR-Tools CP-SAT by default (Python package cpmpy). Use when writing, debugging or explaining CPMpy models, or when the user has chosen CPMpy for scheduling, assignment, packing, sequencing or other combinatorial problems.
license: Apache-2.0
compatibility: Python 3.10+ and cpmpy (installs OR-Tools as a dependency). Other solvers need their own packages through extras. No key or size limits.
metadata:
  domain: constraint-programming
  solver: cpmpy
  solver-license: Apache-2.0
  paradigm: cp
  interfaces: "python"
---

# CPMpy

CPMpy is a Python library for writing constraint models with NumPy-style expressions and global
constraints. It solves them with OR-Tools CP-SAT by default, and can hand the same model to other
solvers installed through extras.

| Interface | Install | Card |
|---|---|---|
| Python | `pip install cpmpy`: [install guide](https://cpmpy.readthedocs.io/en/latest/installation_instructions.html) | [interfaces/python.md](interfaces/python.md) |

Read the card before writing a model. It has a minimal working example, the API, and the
constructs that tend to make models fast with OR-Tools CP-SAT.

## Documentation

- <https://cpmpy.readthedocs.io/en/latest/>: models, variables, global constraints, solver interface, OR-Tools backend
- <https://github.com/CPMpy/cpmpy>: source and README (installation, extras)
- <https://github.com/CPMpy/cpmpy/tree/master/examples>: the official examples
