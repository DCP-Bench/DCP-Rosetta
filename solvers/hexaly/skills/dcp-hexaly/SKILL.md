---
name: dcp-hexaly
description: Hexaly Optimizer (formerly LocalSolver), a hybrid solver that combines local search with bounds for nonlinear models over Boolean, integer, float, list, set and interval decisions, used from Python (hexaly). Use when writing, debugging or explaining Hexaly models, or when the user has chosen Hexaly.
license: Apache-2.0
compatibility: "Python 3.8+ and the hexaly package. Every run needs a Hexaly licence file (license.dat): a paid licence, or a free trial or academic licence after registering on hexaly.com."
metadata:
  domain: constraint-programming
  solver: hexaly
  solver-license: commercial
  paradigm: cp
  interfaces: "python"
---

# Hexaly

Hexaly Optimizer (formerly LocalSolver) is a hybrid solver: local search finds solutions to
models over Boolean, integer, float, list, set and interval decisions, and bounds computed beside
it prove optimality. It is used from Python.

| Interface | Install | Card |
|---|---|---|
| Python | `pip install hexaly`: [install guide](https://www.hexaly.com/docs/last/installation/installationonlinux.html) | [interfaces/python.md](interfaces/python.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with Hexaly.

## Documentation

- <https://www.hexaly.com/docs/last/pythonapi/index.html>: the Python API
- <https://www.hexaly.com/docs/last/modelingprinciples/modelingprinciples.html>: modelling principles
- <https://pypi.org/project/hexaly/>: the package
