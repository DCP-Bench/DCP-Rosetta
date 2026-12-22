---
name: dcp-eclipse
description: ECLiPSe, the ECLiPSe Constraint Logic Programming system, used through its native Prolog interface (eclipse launcher, .ecl files), for finite-domain constraint satisfaction and optimisation in Prolog syntax with libraries ic, ic_global, gfd (Gecode), branch_and_bound and timeout. Use when writing, debugging or explaining ECLiPSe models, or when the user has chosen ECLiPSe for a puzzle, scheduling, assignment or routing problem.
license: Apache-2.0
compatibility: ECLiPSe 7.x from eclipseclp.org. No key or account.
metadata:
  domain: constraint-programming
  solver: ECLiPSe
  solver-license: MPL-1.1
  paradigm: clp
  interfaces: "prolog"
---

# ECLiPSe (CLP)

ECLiPSe is a constraint logic programming system: a Prolog with constraint libraries (`ic`,
`ic_global`, `gfd`, `branch_and_bound`). Models are `.ecl` files run with the `eclipse` launcher.

| Interface | Install | Card |
|---|---|---|
| Prolog | ECLiPSe: [downloads](https://eclipseclp.org/download.html) | [interfaces/prolog.md](interfaces/prolog.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with ECLiPSe.

## Documentation

- <https://eclipseclp.org/doc/>: documentation and the library reference (`ic`, `gfd`, `branch_and_bound`)
