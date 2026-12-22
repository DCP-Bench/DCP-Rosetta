---
name: dcp-clingo
description: clingo, an answer set programming (ASP) system. Writes rules, choice rules and constraints, grounds and solves them, enumerates answer sets and finds proven optimal ones; used from Python (the clingo package). Use when writing, debugging or explaining ASP programs, or when the user has chosen clingo for a combinatorial or logic problem.
license: Apache-2.0
compatibility: Python 3.10+ and the clingo package. No licence key.
metadata:
  domain: constraint-programming
  solver: clingo
  solver-license: MIT
  paradigm: asp
  interfaces: "asp"
---

# clingo

clingo is an answer set programming (ASP) system: it grounds a logic program, then searches for
its answer sets, including proven optimal ones. Programs are written in the ASP language and run
with the `clingo` command or its Python API.

| Interface | Install | Card |
|---|---|---|
| ASP | `pip install clingo`: [install guide](https://github.com/potassco/clingo/blob/master/INSTALL.md) | [interfaces/asp.md](interfaces/asp.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with clingo.

## Documentation

- <https://potassco.org/clingo/>: clingo
- <https://potassco.org/guide/>: the Potassco guide (language, options)
- <https://docs.potassco.org/clingo/python-api/current/>: the Python API
