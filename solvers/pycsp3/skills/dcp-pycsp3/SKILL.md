---
name: dcp-pycsp3
description: PyCSP3 is a Python library (pip package and import pycsp3) that compiles constraint models to XCSP3; the ACE solver ships inside the wheel as a Java jar and solves them. Use when writing, debugging or explaining PyCSP3 models in Python, or when the user has chosen PyCSP3 or ACE for a constraint satisfaction or optimisation problem.
license: Apache-2.0
compatibility: Python 3.10+, pycsp3 (pulls in lxml) and a Java runtime on PATH for the bundled ACE solver. No licence key.
metadata:
  domain: constraint-programming
  solver: ace
  solver-license: MIT
  paradigm: cp
  interfaces: "python"
---

# PyCSP3 with ACE

PyCSP3 is a Python library that compiles constraint models to XCSP3 and solves them with ACE, a
Java constraint solver bundled in the wheel.

| Interface | Install | Card |
|---|---|---|
| Python | `pip install pycsp3`: [PyPI](https://pypi.org/project/pycsp3/) | [interfaces/python.md](interfaces/python.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with ACE.

## Documentation

- <https://pycsp.org/>: documentation and models
- <https://github.com/xcsp3team/pycsp3>: source
- <https://github.com/xcsp3team/ace>: the ACE solver
