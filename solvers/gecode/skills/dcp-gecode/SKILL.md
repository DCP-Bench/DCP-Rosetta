---
name: dcp-gecode
description: Gecode, a propagation-based constraint programming solver with a large library of global constraints, propagation levels and DFS/BAB search, used from C++ (gecode/int.hh, minimodel.hh, search.hh) with Space subclasses. Use when writing, debugging or explaining Gecode models in C++, or choosing a global constraint or branching for one.
license: Apache-2.0
compatibility: "C++: a C++17 compiler and Gecode 6.2. No key or size limits."
metadata:
  domain: constraint-programming
  solver: gecode
  solver-license: MIT
  paradigm: cp
  interfaces: "cpp"
---

# Gecode

Gecode is a propagation-based constraint programming solver with a large library of global
constraints and depth-first or branch-and-bound search, used from C++.

| Interface | Install | Card |
|---|---|---|
| C++ | Gecode: [downloads](https://www.gecode.org/download.html) | [interfaces/cpp.md](interfaces/cpp.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with Gecode.

## Documentation

- <https://www.gecode.org/doc/6.2.0/reference/>: the reference
- <https://www.gecode.org/doc-latest/MPG.pdf>: Modeling and Programming with Gecode
- <https://github.com/Gecode/gecode>: source and examples
