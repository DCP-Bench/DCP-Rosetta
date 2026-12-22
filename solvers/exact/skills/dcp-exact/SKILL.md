---
name: dcp-exact
description: Exact, a pseudo-Boolean and integer linear solver with Python bindings (package exact, import exact, class Exact) that builds models from named integer and 0/1 variables, linear constraints, reification and multiplication. Use when writing, debugging or explaining an integer linear or pseudo-Boolean model with Exact, or when the user asks for Exact's Python API.
license: Apache-2.0
compatibility: Python 3.12 and the exact package (precompiled for x86_64 Linux and Windows).
metadata:
  domain: constraint-programming
  solver: exact
  solver-license: AGPL-3.0-only
  paradigm: pb
  interfaces: "python"
---

# Exact

Exact is a pseudo-Boolean and integer linear solver with Python bindings: a model is named
integer and 0/1 variables plus linear constraints, solved by conflict-driven search.

| Interface | Install | Card |
|---|---|---|
| Python | `pip install exact`: [PyPI](https://pypi.org/project/exact/) | [interfaces/python.md](interfaces/python.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with Exact.

## Documentation

- <https://gitlab.com/nonfiction-software/exact>: source, `src/Exact.hpp` and the Python examples
- <https://pypi.org/project/exact/>: the package
