---
name: dcp-picat
description: Picat, a logic-based language whose constraint modules cp and sat solve finite-domain and SAT-encoded problems. Use when writing, debugging or explaining Picat models with cp or sat, or when a user has chosen Picat for a constraint or optimisation problem.
license: Apache-2.0
compatibility: Picat 3.9 on Linux, macOS or Windows. The mip and smt modules need external solvers and are not covered.
metadata:
  domain: constraint-programming
  solver: picat
  solver-license: MPL-2.0
  paradigm: cp
  interfaces: "picat"
---

# Picat (cp and sat)

Picat is a rule-based logic language whose `cp` and `sat` modules solve finite-domain
constraint problems by propagation or by encoding to SAT. Programs are `.pi` files run with the
`picat` command.

| Interface | Install | Card |
|---|---|---|
| Picat | Picat: [downloads](https://picat-lang.org/download.html) | [interfaces/picat.md](interfaces/picat.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with Picat.

## Documentation

- <https://picat-lang.org/download/picat_guide_html/picat_guide.html>: the user's guide
- <https://picat-lang.org/modules.html>: the modules
