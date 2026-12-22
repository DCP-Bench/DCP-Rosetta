---
name: dcp-pysat
description: PySAT (python-sat), a Python library for SAT and MaxSAT modelling with CNF and WCNF formulas, cardinality and pseudo-Boolean encoders, finite-domain integers (pysat.integer), SAT solvers such as Glucose, and the RC2 MaxSAT solver. Use when writing, debugging or explaining SAT, MaxSAT or pseudo-Boolean models in Python with pysat, or when a puzzle or optimisation problem should be modelled with pysat.
license: Apache-2.0
compatibility: Python 3.10+ and python-sat with the pblib extra. Building pypblib from source needs a C++ compiler.
metadata:
  domain: constraint-programming
  solver: pysat (glucose42, RC2)
  solver-license: MIT
  paradigm: sat
  interfaces: "python"
---

# PySAT

PySAT is a Python toolkit for SAT and MaxSAT: formulas of clauses (`CNF`, or a `WCNF` whose
weighted soft clauses are the objective), encoders for cardinality, pseudo-Boolean and integer
constraints, SAT solvers and the RC2 MaxSAT solver.

| Interface | Install | Card |
|---|---|---|
| Python | `pip install "python-sat[pblib]"`: [install guide](https://pysathq.github.io/installation/) | [interfaces/python.md](interfaces/python.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with PySAT's SAT and MaxSAT solvers.

## Documentation

- <https://pysathq.github.io/>: documentation, installation and the API reference
- <https://github.com/pysathq/pysat>: source and examples
