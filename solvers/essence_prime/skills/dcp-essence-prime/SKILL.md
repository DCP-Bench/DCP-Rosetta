---
name: dcp-essence-prime
description: Essence' constraint modelling language run with Savile Row and its bundled Minion CP solver (given/find/letting, matrices, globals, minimising/maximising, .param files, solution files, -all-solutions, branching). Use when writing, running or debugging .eprime models, or when the user has chosen Essence', Savile Row or Minion.
license: Apache-2.0
compatibility: Savile Row (Linux tarball with Minion bundled) and Java 15+ on PATH. No licence key.
metadata:
  domain: constraint-programming
  solver: minion
  solver-license: "Savile Row: GPL-3.0; Minion: GPL-2.0"
  paradigm: cp
  interfaces: "essence_prime"
---

# Essence' with Savile Row and Minion

Essence' is a typed constraint modelling language. Savile Row reads a model (`.eprime`) and a
parameter file (`.param`), reformulates them, and solves with Minion, a constraint solver bundled
with it.

| Interface | Install | Card |
|---|---|---|
| Essence' | Savile Row: [downloads](https://www-users.york.ac.uk/peter.nightingale/savilerow/) | [interfaces/essence_prime.md](interfaces/essence_prime.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with Savile Row and Minion.

## Documentation

- <https://www-users.york.ac.uk/peter.nightingale/savilerow/>: Savile Row, its manual and releases
