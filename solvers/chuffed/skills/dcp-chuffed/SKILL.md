---
name: dcp-chuffed
description: Chuffed, a lazy clause generation constraint programming solver, used directly from C++ through its native API (Problem subclass, IntVar/BoolView, int_linear, all_different, cumulative, branch, optimize, engine.solve), built with CMake. Use when writing, building, debugging or explaining C++ programs that model with Chuffed, or when the user has chosen Chuffed's C++ API.
license: Apache-2.0
compatibility: "C++: a C++17 compiler, CMake 3.18+ and Chuffed built from source. No key or size limit."
metadata:
  domain: constraint-programming
  solver: chuffed
  solver-license: MIT
  paradigm: cp
  interfaces: "cpp"
---

# Chuffed

Chuffed is a constraint programming solver with lazy clause generation: its propagators explain
their inferences as clauses, so it learns from failures like a SAT solver. It is used from C++
through its native API.

| Interface | Install | Card |
|---|---|---|
| C++ | Chuffed, built from source: [repository](https://github.com/chuffed/chuffed) | [interfaces/cpp.md](interfaces/cpp.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with Chuffed.

## Documentation

- <https://github.com/chuffed/chuffed>: source, headers (`chuffed/core/engine.h`, `globals/globals.h`, `vars/int-var.h`) and examples
