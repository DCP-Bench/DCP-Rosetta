---
name: dcp-cvc5
description: cvc5, an SMT solver used for finite-domain combinatorial models, from Python (pip package cvc5, module cvc5.pythonic, Z3-style). Use when writing, debugging or explaining cvc5 models in Python, or when the user has chosen cvc5 for a constraint or scheduling problem.
license: Apache-2.0
compatibility: Python 3.10+ and the cvc5 package. No key or size limit.
metadata:
  domain: constraint-programming
  solver: cvc5
  solver-license: BSD-3-Clause
  paradigm: smt
  interfaces: "python"
---

# cvc5

cvc5 is an SMT solver. Its Python API, `cvc5.pythonic`, builds integer, Boolean and array
formulas with the same operators as Z3.

| Interface | Install | Card |
|---|---|---|
| Python | `pip install cvc5`: [downloads](https://cvc5.github.io/downloads.html) | [interfaces/python.md](interfaces/python.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with cvc5.

## Documentation

- <https://cvc5.github.io/docs/>: documentation, the Python pythonic API and options
- <https://pypi.org/project/cvc5/>: the package
