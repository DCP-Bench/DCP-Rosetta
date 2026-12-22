---
name: dcp-z3
description: Z3, an SMT solver with a Python API (pip package z3-solver, import z3) for integer, Boolean and array constraints, satisfiability checks, optimisation and solution enumeration. Use when writing, debugging or explaining Z3 models in Python, or when the user has chosen Z3 for a constraint or scheduling problem.
license: Apache-2.0
compatibility: Python 3 and the z3-solver package. No key or size limit.
metadata:
  domain: constraint-programming
  solver: z3
  solver-license: MIT
  paradigm: smt
  interfaces: "python"
---

# Z3

Z3 is an SMT solver from Microsoft: it decides satisfiability of formulas over integers, reals,
Booleans and arrays, and optimises. It is used from Python (`import z3`).

| Interface | Install | Card |
|---|---|---|
| Python | `pip install z3-solver`: [repository](https://github.com/Z3Prover/z3) | [interfaces/python.md](interfaces/python.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with Z3.

## Documentation

- <https://microsoft.github.io/z3guide/>: the Z3 guide (arithmetic, optimisation)
- <https://z3prover.github.io/api/html/namespacez3py.html>: the Python API
- <https://github.com/Z3Prover/z3>: source
