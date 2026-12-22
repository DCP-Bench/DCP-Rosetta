---
name: dcp-choco
description: Choco, an open-source constraint programming solver with integer, Boolean and set variables, a large catalogue of global constraints (all different, cumulative, table, circuit, regular and more), reification and optimisation, used from Java (choco-solver) or Python (pychoco, no Java install needed). Use when writing, debugging or explaining Choco models in either language, or when the user has chosen Choco for a constraint or scheduling problem.
license: Apache-2.0
compatibility: "Java: a JDK and the choco-solver jar. Python: Python 3.12 and pychoco, no Java install needed. No key or size limits."
metadata:
  domain: constraint-programming
  solver: choco
  solver-license: "Java: BSD-3-Clause; Python: BSD-4-Clause"
  paradigm: cp
  interfaces: "java, python"
---

# Choco

Choco is an open-source constraint programming solver written in Java, built on propagation with a
large catalogue of global constraints. Use it from Java directly, or from Python through pychoco,
which bundles Choco as a native library.

| Interface | Install | Card |
|---|---|---|
| Java | `org.choco-solver:choco-solver` from Maven Central (tested 6.0.1); the `jar-with-dependencies` artifact works on a plain classpath | [interfaces/java.md](interfaces/java.md) |
| Python | `pip install pychoco` (tested 0.2.1) | [interfaces/python.md](interfaces/python.md) |

Read the card for your language before writing a model. Each card has a minimal working
example, the API, and the constructs that tend to make models fast with Choco.
