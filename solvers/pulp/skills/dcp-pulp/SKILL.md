---
name: dcp-pulp
description: PuLP, a modelling library for linear and mixed-integer programs solved by the CBC solver it bundles, used from Python. Use when writing, debugging or explaining PuLP models, or when a linear or integer program must be solved with PuLP or CBC.
license: Apache-2.0
compatibility: Python 3.10+ and PuLP 3.x, which bundles CBC. No key or size limits.
metadata:
  domain: constraint-programming
  solver: pulp
  solver-license: "PuLP: MIT; CBC: EPL-2.0"
  paradigm: mip
  interfaces: "python"
---

# PuLP

PuLP is a Python modelling library for linear and mixed-integer programs; PuLP 3.x bundles the
CBC solver it hands them to.

| Interface | Install | Card |
|---|---|---|
| Python | `pip install pulp`: [install guide](https://coin-or.github.io/pulp/main/installing_pulp_at_home.html) | [interfaces/python.md](interfaces/python.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with CBC.

## Documentation

- <https://coin-or.github.io/pulp/>: documentation, solver configuration and the API reference
