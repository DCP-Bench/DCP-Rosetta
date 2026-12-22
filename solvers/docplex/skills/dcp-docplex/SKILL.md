---
name: dcp-docplex
description: DOcplex (docplex.mp), the Python modelling API of IBM CPLEX, for mixed-integer linear models with integer, binary and continuous variables, linear, indicator and logical constraints, optimisation and enumeration of solutions. Use when writing, debugging or explaining a model with docplex or CPLEX in Python, or when a problem such as assignment, scheduling, packing or selection should be modelled with docplex.
license: Apache-2.0
compatibility: Python 3 with the docplex and cplex packages. The pip cplex package is the CPLEX Community Edition, limited to 1000 variables and 1000 constraints per model; larger models need a full CPLEX licence.
metadata:
  domain: constraint-programming
  solver: CPLEX
  solver-license: "CPLEX: commercial; docplex: Apache-2.0"
  paradigm: mip
  interfaces: "python"
---

# DOcplex (CPLEX)

DOcplex is the Python modelling API of IBM CPLEX: a `docplex.mp` `Model` of variables and
constraints is handed to CPLEX, which proves optimality for mixed-integer linear programs.

| Interface | Install | Card |
|---|---|---|
| Python | `pip install docplex cplex`: [install guide](https://ibmdecisionoptimization.github.io/docplex-doc/getting_started_python.html) | [interfaces/python.md](interfaces/python.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with CPLEX.

## Documentation

- <https://ibmdecisionoptimization.github.io/docplex-doc/>: DOcplex documentation and the `docplex.mp.model` reference
- <https://github.com/IBMDecisionOptimization/docplex>: source
