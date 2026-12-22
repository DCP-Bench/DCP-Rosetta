---
name: dcp-idp-z3
description: "IDP-Z3, a reasoning engine for FO(.) (\"FO-dot\") knowledge bases (vocabulary, theory, structure) built on Z3; pip package idp-engine, Python module idp_engine, command idp-engine. Use when writing, debugging or explaining FO(.) models, model expansion or optimisation with IDP-Z3, or when the user has chosen IDP-Z3 for a constraint, configuration or scheduling problem."
license: Apache-2.0
compatibility: Python 3.11+ on x86_64 Linux with glibc 2.28+ (the sli-lib dependency ships only as a manylinux_2_28 wheel) and the idp-engine package. No licence key or size limit.
metadata:
  domain: constraint-programming
  solver: idp-z3
  solver-license: LGPL-3.0
  paradigm: smt
  interfaces: "idp"
---

# IDP-Z3 (FO(·))

IDP-Z3 is a reasoning engine built on Z3 for knowledge bases in FO(·), typed first-order logic
with aggregates and definitions: a vocabulary, a theory and a structure, run by the
`idp-engine` command or from Python.

| Interface | Install | Card |
|---|---|---|
| FO(·) | `pip install idp-engine`: [docs](https://docs.idp-z3.be/en/stable/introduction.html) | [interfaces/idp.md](interfaces/idp.md) |

Read the card before writing a model. It has a minimal working
example, the API, and the constructs that tend to make models fast with IDP-Z3.

## Documentation

- <https://docs.idp-z3.be/en/stable/>: the FO(·) language and the IDP-Z3 engine
- <https://pypi.org/project/idp-engine/>: the package
