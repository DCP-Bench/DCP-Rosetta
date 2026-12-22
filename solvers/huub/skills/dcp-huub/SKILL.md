---
name: dcp-huub
description: Huub, a constraint programming solver written in Rust (crate huub) that uses lazy clause generation, with integer and Boolean decision variables, linear, element, table, cumulative and disjunctive constraints, and proven optimisation. Use when writing, debugging or explaining a constraint or optimisation model in Rust with Huub, or when the user has chosen Huub.
license: Apache-2.0
compatibility: Rust with cargo, the huub crate, and a C++ compiler (g++) on PATH, because huub builds the CaDiCaL SAT solver. Needs network access, or a vendored copy of the crates.
metadata:
  domain: constraint-programming
  solver: huub
  solver-license: MPL-2.0
  paradigm: cp
  interfaces: "rust"
---

# Huub

Huub is a constraint programming solver with lazy clause generation, written in Rust: decision
variables and constraints are posted on a `Model`, which is lowered to a `Solver`.

| Interface | Install | Card |
|---|---|---|
| Rust | `cargo add huub`: [repository](https://github.com/huub-solver/huub) | [interfaces/rust.md](interfaces/rust.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with Huub.

## Documentation

- <https://docs.rs/huub/>: API documentation
- <https://github.com/huub-solver/huub>: source
