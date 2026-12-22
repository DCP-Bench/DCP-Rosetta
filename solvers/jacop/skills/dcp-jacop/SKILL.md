---
name: dcp-jacop
description: JaCoP, a constraint programming (CP) solver over finite integer domains, used from Java (org.jacop:jacop; packages org.jacop.core, .constraints, .search). Use when writing, debugging or explaining JaCoP models - scheduling, assignment, puzzles, optimisation with global constraints - or when the user has chosen JaCoP.
license: Apache-2.0
compatibility: "Java: a JDK 16+ and the org.jacop:jacop jar. No licence key."
metadata:
  domain: constraint-programming
  solver: jacop
  solver-license: AGPL-3.0
  paradigm: cp
  interfaces: "java"
---

# JaCoP

JaCoP is a constraint programming solver over finite integer domains, used as a Java library:
constraints are imposed on a `Store`, and a separate search object labels the variables.

| Interface | Install | Card |
|---|---|---|
| Java | `org.jacop:jacop` (Maven Central): [repository](https://github.com/radsz/jacop) | [interfaces/java.md](interfaces/java.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with JaCoP.

## Documentation

- <https://javadoc.io/doc/org.jacop/jacop/>: the Javadoc
- <https://github.com/radsz/jacop>: source, the JaCoP guide and examples
