---
name: dcp-hermax
description: hermax is a MaxSAT modelling library (hermax.model.Model over PySAT) with Boolean and integer variables, native linear, pseudo-Boolean, table and scheduling constraints, a minimised objective compiled to weighted soft clauses, and solution enumeration. Python binding (pip package hermax). Use when writing, debugging or explaining hermax models or MaxSAT-style optimisation, or when the user has chosen hermax.
license: Apache-2.0
compatibility: Python 3 and the hermax package (installs python-sat). No key or account.
metadata:
  domain: constraint-programming
  solver: hermax
  solver-license: Apache-2.0
  paradigm: maxsat
  interfaces: "python"
---

# hermax (MaxSAT)

hermax is a MaxSAT modelling library over PySAT: Boolean and integer variables, linear,
pseudo-Boolean and scheduling constraints, and a minimised objective compiled to weighted soft
clauses.

| Interface | Install | Card |
|---|---|---|
| Python | `pip install hermax`: [PyPI](https://pypi.org/project/hermax/) | [interfaces/python.md](interfaces/python.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with hermax.

## Documentation

- <https://hermax.readthedocs.io/en/latest/>: documentation
- <https://github.com/josalhor/hermax>: source
