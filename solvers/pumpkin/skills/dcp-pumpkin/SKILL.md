---
name: dcp-pumpkin
description: Pumpkin, a constraint solver written in Rust (crate pumpkin-solver) with lazy clause generation, integer and Boolean variables, linear and global constraints, and proven optimisation. Use when writing, debugging or explaining a constraint or optimisation model with Pumpkin, in Rust, or when the user has chosen Pumpkin.
license: Apache-2.0
compatibility: Rust with cargo, the pumpkin-solver crate, git on PATH while building, and network access or a vendored copy of the crates. Build with NO_CHECKERS=true.
metadata:
  domain: constraint-programming
  solver: pumpkin
  solver-license: MIT OR Apache-2.0
  paradigm: cp
  interfaces: "rust"
---

# Pumpkin

Pumpkin is a constraint programming solver with lazy clause generation, written in Rust by the
ConSol Lab at TU Delft: variables and constraints are created on a solver object, which then
satisfies or optimises.

| Interface | Install | Card |
|---|---|---|
| Rust | `cargo add pumpkin-solver`: [repository](https://github.com/consol-lab/pumpkin) | [interfaces/rust.md](interfaces/rust.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with Pumpkin.

## Documentation

- <https://docs.rs/pumpkin-solver/>: API documentation
- <https://github.com/consol-lab/pumpkin>: source
