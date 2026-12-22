---
name: dcp-paramita
description: Paramita SAT and MaxSAT framework, used from Python - Bool variables, propositional operators and pseudo-Boolean constraints from paramita.modelling, integers encoded as Booleans, satisfiability and all-solutions enumeration with CaDiCaL, and optimisation as MaxSAT with EvalMaxSAT2022. Use when writing, debugging or explaining Paramita models, or when the user has chosen Paramita for a SAT, MaxSAT or pseudo-Boolean problem.
license: Apache-2.0
compatibility: Python 3.12 and paramita with the Cadical300 and EvalMaxSAT2022 plugins built from paramita-plugins (CMake and a C++ compiler). No licence key, no size limit.
metadata:
  domain: constraint-programming
  solver: paramita
  solver-license: not stated (no licence published with the package or its plugins)
  paradigm: sat
  interfaces: "python"
---

# Paramita

Paramita is a SAT and MaxSAT framework for Python: Boolean variables, propositional operators
and pseudo-Boolean constraints, solved with SAT and MaxSAT solver plugins (CaDiCaL,
EvalMaxSAT2022).

| Interface | Install | Card |
|---|---|---|
| Python | `pip install paramita`, plus its solver plugins: [docs](https://ulog.udl.cat/static/doc/paramita/) | [interfaces/python.md](interfaces/python.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with Paramita's SAT and MaxSAT solvers.

## Documentation

- <https://ulog.udl.cat/static/doc/paramita/>: documentation
- <https://codeberg.org/paramita/paramita-plugins>: the solver plugins
