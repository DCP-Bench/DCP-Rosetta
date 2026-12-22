---
name: dcp-highs
description: HiGHS, a mixed-integer linear programming solver, used from C++ through its Highs class (built from source). Use when writing, debugging or explaining HiGHS C++ code for MIP or LP models, or when the user has chosen HiGHS.
license: Apache-2.0
compatibility: "C++: a C++17 compiler, CMake 3.15+ and HiGHS built from source. No key, no size limits."
metadata:
  domain: optimisation
  solver: highs
  solver-license: MIT
  paradigm: mip
  interfaces: "cpp"
---

# HiGHS

HiGHS is an open-source solver for linear and mixed-integer linear programs, used from C++
through its `Highs` class.

| Interface | Install | Card |
|---|---|---|
| C++ | HiGHS, built from source: [install guide](https://ergo-code.github.io/HiGHS/stable/installation/) | [interfaces/cpp.md](interfaces/cpp.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with HiGHS.

## Documentation

- <https://ergo-code.github.io/HiGHS/>: documentation
- <https://github.com/ERGO-Code/HiGHS>: source, the C++ API (`highs/Highs.h`) and examples
