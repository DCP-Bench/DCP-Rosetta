---
name: dcp-python-mip
description: Python-MIP (import mip), a Python library for linear and mixed-integer programs, solved by its default solver CBC. Use when writing, debugging or explaining Python-MIP models, or when a linear or integer program must be solved in Python with mip or CBC.
license: Apache-2.0
compatibility: Python 3.10+ and mip, which installs CBC through cbcbox. No licence limits for CBC. Gurobi is used only if gurobipy is installed.
metadata:
  domain: constraint-programming
  solver: cbc
  solver-license: EPL-2.0
  paradigm: mip
  interfaces: "python"
---

# Python-MIP

Python-MIP (`import mip`) is a Python library for linear and mixed-integer programs, solved by
its default solver CBC.

| Interface | Install | Card |
|---|---|---|
| Python | `pip install mip`: [install guide](https://python-mip.readthedocs.io/en/latest/install.html) | [interfaces/python.md](interfaces/python.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with CBC.

## Documentation

- <https://python-mip.readthedocs.io/en/latest/>: documentation and classes
- <https://github.com/coin-or/python-mip>: source
