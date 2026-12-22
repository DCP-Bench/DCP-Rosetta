---
name: dcp-pindakaas
description: Pindakaas, a library that encodes Boolean and integer constraints (clauses, propositional formulas, linear, pseudo-Boolean and cardinality constraints, integer variables) into CNF and solves them with the bundled CaDiCaL SAT solver, used from Rust (crate pindakaas). Use when writing, debugging or explaining a SAT or pseudo-Boolean model with Pindakaas, when a constraint has to be hand-encoded to clauses, or when the user has chosen Pindakaas.
license: Apache-2.0
compatibility: Rust with cargo, the pindakaas crate, and a C++ compiler (g++) on PATH, because the crate builds the CaDiCaL SAT solver. Needs network access, or a vendored copy of the crates.
metadata:
  domain: sat
  solver: cadical
  solver-license: MPL-2.0
  paradigm: sat
  interfaces: "rust"
---

# Pindakaas

Pindakaas is a Rust library that encodes Boolean and integer constraints (clauses, linear,
pseudo-Boolean and cardinality constraints) into CNF and solves them with the bundled CaDiCaL SAT
solver.

| Interface | Install | Card |
|---|---|---|
| Rust | `cargo add pindakaas`: [repository](https://github.com/pindakaashq/pindakaas) | [interfaces/rust.md](interfaces/rust.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with Pindakaas.

## Documentation

- <https://docs.rs/pindakaas/>: API documentation
- <https://github.com/pindakaashq/pindakaas>: source
