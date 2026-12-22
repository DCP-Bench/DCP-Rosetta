---
name: dcp-minizinc
description: MiniZinc constraint modelling language solved by the Gecode constraint solver, from the command line or the minizinc-python API (package minizinc). Use when writing, running or debugging MiniZinc (.mzn) models, listing all or all optimal solutions, or using Gecode through MiniZinc.
license: Apache-2.0
compatibility: MiniZinc on PATH (the bundle includes Gecode); the Python API needs the minizinc package. No licence key.
metadata:
  domain: constraint-programming
  solver: minizinc
  solver-license: "MiniZinc: MPL-2.0; Gecode: MIT"
  paradigm: cp
  interfaces: "minizinc"
---

# MiniZinc with Gecode

MiniZinc is a declarative constraint modelling language: a model is flattened to FlatZinc and
solved by a backend, here Gecode, a propagation-based constraint solver. Models run with the
`minizinc` command or the minizinc-python API.

| Interface | Install | Card |
|---|---|---|
| MiniZinc | The MiniZinc bundle: [downloads](https://www.minizinc.org/downloads/) | [interfaces/minizinc.md](interfaces/minizinc.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with Gecode.

## Documentation

- <https://docs.minizinc.dev/>: the MiniZinc handbook and library reference
- <https://python.minizinc.dev/en/latest/>: minizinc-python
