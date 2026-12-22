---
name: dcp-swipl
description: SWI-Prolog CLP(FD), the finite-domain constraint solver in library(clpfd) of SWI-Prolog 9.x, for constraint satisfaction and optimisation in Prolog. Use when writing, debugging or explaining clpfd models, global constraints, labelling or optimisation in SWI-Prolog, or when the user has chosen SWI-Prolog for a puzzle, scheduling, assignment or counting problem.
license: Apache-2.0
compatibility: SWI-Prolog 9.2 or later with its bundled library(clpfd) and library(time). No key or account.
metadata:
  domain: constraint-programming
  solver: SWI-Prolog CLP(FD)
  solver-license: BSD-2-Clause
  paradigm: clp
  interfaces: "prolog"
---

# SWI-Prolog CLP(FD)

SWI-Prolog's `library(clpfd)` is a finite-domain constraint solver for Prolog: constraints are
ordinary goals that propagate as they are posted, and labelling searches.

| Interface | Install | Card |
|---|---|---|
| Prolog | SWI-Prolog: [downloads](https://www.swi-prolog.org/download/stable) | [interfaces/prolog.md](interfaces/prolog.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with SWI-Prolog CLP(FD).

## Documentation

- <https://www.swi-prolog.org/pldoc/man?section=clpfd>: the clpfd manual
- <https://github.com/SWI-Prolog/swipl-devel/blob/master/library/clp/clpfd.pl>: the library source
