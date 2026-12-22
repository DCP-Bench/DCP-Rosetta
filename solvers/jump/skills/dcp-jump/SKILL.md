---
name: dcp-jump
description: JuMP, the Julia modelling language for optimisation, with HiGHS as its mixed-integer linear programming solver (Julia, packages JuMP and HiGHS.jl). Use when writing, debugging or explaining JuMP models solved with HiGHS, or when the user has chosen JuMP for an optimisation problem.
license: Apache-2.0
compatibility: Julia with the JuMP and HiGHS.jl packages. No licence key or size limit.
metadata:
  domain: constraint-programming
  solver: HiGHS
  solver-license: "JuMP: MPL-2.0; HiGHS: MIT"
  paradigm: mip
  interfaces: "julia"
---

# JuMP (HiGHS)

JuMP is the Julia modelling language for optimisation: variables, constraints and an objective,
solved here by HiGHS, an open-source mixed-integer linear programming solver.

| Interface | Install | Card |
|---|---|---|
| Julia | `Pkg.add(["JuMP", "HiGHS"])`: [install guide](https://jump.dev/JuMP.jl/stable/installation/) | [interfaces/julia.md](interfaces/julia.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with HiGHS.

## Documentation

- <https://jump.dev/JuMP.jl/stable/>: JuMP documentation
- <https://github.com/jump-dev/HiGHS.jl>: the HiGHS wrapper
- <https://ergo-code.github.io/HiGHS/stable/>: HiGHS
