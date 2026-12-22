---
name: dcp-ortools-cp-sat
description: OR-Tools CP-SAT, Google's constraint programming and integer optimisation solver (propagation with clause learning), used from C++ (CpModelBuilder) or Python (ortools.sat.python.cp_model). Use when writing, debugging or explaining CP-SAT models in either language, for scheduling, assignment, packing or other combinatorial problems.
license: Apache-2.0
compatibility: "C++: a C++17 compiler, CMake 3.18+ and the OR-Tools C++ binary archive. Python: Python 3.10+ and the ortools package. No key or account."
metadata:
  domain: constraint-programming
  solver: ortools-cp-sat
  solver-license: Apache-2.0
  paradigm: cp
  interfaces: "cpp, python"
---

# OR-Tools CP-SAT

CP-SAT is the constraint programming and integer optimisation solver of Google OR-Tools: it
combines propagation with clause learning, over integer and Boolean variables. It is used from C++
or Python.

| Interface | Install | Card |
|---|---|---|
| C++ | OR-Tools C++ library: [install guide](https://developers.google.com/optimization/install/cpp) | [interfaces/cpp.md](interfaces/cpp.md) |
| Python | `pip install ortools`: [install guide](https://developers.google.com/optimization/install/python) | [interfaces/python.md](interfaces/python.md) |

Read the card for your language before writing a model. Each card has a minimal working
example, the API, and the constructs that tend to make models fast with OR-Tools CP-SAT.

## Documentation

- <https://developers.google.com/optimization/cp/cp_solver>: CP-SAT guide
- <https://github.com/google/or-tools>: source, `ortools/sat/cp_model.h` and `cp_model.proto`
