---
name: dcp-scip
description: SCIP, a branch-and-cut mixed-integer and nonlinear solver with native general constraints (and/or/xor, indicator, cardinality, SOS, cumulative, nonlinear), used from Python (PySCIPOpt, pip package and import `pyscipopt`). Use when writing, debugging or explaining SCIP models in Python, or when the user has chosen SCIP for an optimisation or feasibility problem.
license: Apache-2.0
compatibility: Python 3.8+ and pyscipopt, whose wheel bundles SCIP. No licence key or size limit.
metadata:
  domain: constraint-programming
  solver: scip
  solver-license: "SCIP: Apache-2.0; PySCIPOpt: MIT"
  paradigm: mip
  interfaces: "python"
---

# SCIP

SCIP is a branch-and-cut solver for mixed-integer and nonlinear programs, with native general
constraints (and/or/xor, indicator, cardinality, SOS, cumulative). It is used from Python through
PySCIPOpt.

| Interface | Install | Card |
|---|---|---|
| Python | `pip install pyscipopt`: [install guide](https://pyscipopt.readthedocs.io/en/latest/install.html) | [interfaces/python.md](interfaces/python.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with SCIP.

## Documentation

- <https://pyscipopt.readthedocs.io/en/latest/>: PySCIPOpt documentation
- <https://github.com/scipopt/PySCIPOpt>: source and examples
- <https://www.scipopt.org/doc/html/PARAMETERS.php>: SCIP parameters
