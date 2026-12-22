---
name: dcp-maxicp
description: MaxiCP, a constraint programming solver from UCLouvain with integer and Boolean variables, global constraints, interval variables for scheduling, depth-first search, optimisation and solution enumeration, used from Java (org.maxicp:maxicp) through its raw API. Use when writing, debugging or explaining MaxiCP models, or when the user has chosen MaxiCP for a constraint or scheduling problem.
license: Apache-2.0
compatibility: "Java: a JDK 21 and the MaxiCP jar. No key, account or size limits."
metadata:
  domain: constraint-programming
  solver: maxicp
  solver-license: MIT
  paradigm: cp
  interfaces: "java"
---

# MaxiCP

MaxiCP is a constraint programming solver from UCLouvain, used from Java through its raw API:
constraints are posted on a `CPSolver`, and a depth-first search follows the branching you give it.

| Interface | Install | Card |
|---|---|---|
| Java | `org.maxicp:maxicp` (Maven Central): [repository](https://github.com/aia-uclouvain/maxicp) | [interfaces/java.md](interfaces/java.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with MaxiCP.

## Documentation

- <http://www.maxicp.org>: MaxiCP
- <https://github.com/aia-uclouvain/maxicp>: source and examples
