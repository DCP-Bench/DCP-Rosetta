# Solver skill template

The shape a standalone solver skill follows: a router and one card per language binding.

## Layout

```
solvers/<solver>/
  skills/dcp-<solver>/          the published skill
    SKILL.md                    the router: frontmatter, what the solver is, install table, card links, documentation
    interfaces/<interface>.md   the card of one binding, written with skills/solver-skill-card
  sources.md                    not published: tested versions, how each card was verified
  <interface>/                  the integrations
```

Nothing else. `generation.skills validate` rejects other files and folders (no `assets/`,
`references/`), a router over 60 lines, and a card over 200 lines or 5000 characters or
without its `## Minimal working example` and `## API` sections.

`<solver>` is the solver's name (`choco`, `ortools-cp-sat`, `pumpkin`), never solver plus
language. The skill's folder and `name` add the `dcp-` prefix (`dcp-choco`): skills have no
namespace, and an upstream skill named after the solver would otherwise shadow this one, or
this one it. `<interface>` is the language (`java`, `python`, `cpp`, `rust`, `julia`), or the
modelling language for a tool that is its own (`minizinc`, `asp`); use the binding's own name
(`pychoco`) only when one language has two bindings. A skill with one binding has the same
shape, so another binding is one more card and one more table row.

## SKILL.md (the router)

````markdown
---
name: dcp-<solver>
description: <What the solver is: paradigm, and each binding with its package/import name (Java: choco-solver; Python: pychoco).> Use when <writing, debugging or explaining models with it in any of these languages; typical problem words; the user has chosen this solver>.
license: Apache-2.0
compatibility: <Per binding: language/runtime version and package, no tested versions (those go in sources.md only)>; <licence or size limits, if any>
metadata:
  domain: constraint-programming
  solver: <solver>
  solver-license: "<SPDX id of the solver's own licence, or commercial; per binding when they differ: Java: BSD-3-Clause; Python: MIT>"
  paradigm: <cp | sat | maxsat | smt | mip | asp | clp | ls>
  interfaces: "<interface>[, <interface> ...]"
  related-skills: "<owner>/<repo>[, ...]"   # only if a complementary skill was found and not bundled
---

# <Solver>

<Two to four lines: what kind of solver or modelling layer it is, and which bindings exist.>

| Interface | Install | Card |
|---|---|---|
| <Language> | `<package or one-line install command>`: [install guide](<vendor's install page>) | [interfaces/<interface>.md](interfaces/<interface>.md) |

Read the card for your language before writing a model. Each card has a minimal working
example, the API, and the constructs that tend to make models fast with <engine>.

## Documentation

- <URL of an official page>: <what it covers>
````

Rules:

- **Description**: what and when, in at most ~400 characters; not a list of contents. Name
  every covered binding and its package, so the skill triggers for each.
- **License**: always `Apache-2.0`. It licenses the skill text, not the solver. The
  solver's own licence goes in `metadata.solver-license` (an SPDX identifier from the
  package metadata or the repository's LICENSE, or `commercial`), its limits (size-limited
  free editions, licence keys, how the licence is found in general terms) in `compatibility`.
- **Install: link, don't copy.** The cell names the package (`pip install ortools`,
  `org.jacop:jacop` from Maven Central) or the product to download, and links the vendor's
  own install page, the unversioned one (`stable`, `latest`). No multi-step instructions,
  archive URLs, checksums or build flags: they change with each release and the copy goes
  stale. What the install needs (a compiler, a JDK, a build flag) goes in `compatibility`.
- **`metadata.interfaces`** lists the bindings native first: the catalogue shows them in
  that order.
- **Documentation**: the official pages the cards were written from, one line each, and
  any skill or text whose claims were reused (URL and licence).
- **No modelling in the router.** API facts, pitfalls and examples belong in the card;
  the router only says what the solver is, how to get it, and which card to read.
- **Keep test material out**: the toy problems' output format, test results and sandbox
  quirks go in the report, not in the skill or `sources.md`.

## interfaces/\<interface\>.md (the card)

Written and verified with `skills/solver-skill-card`, which holds the card template, its
rules and its budget. The card is general solver knowledge: no harness, runner, image or
licence facts.

## sources.md (in solvers/\<solver\>/)

````markdown
# Sources for `<solver>`

The documentation the cards were written from is listed in the skill's router,
[skills/dcp-<solver>/SKILL.md](skills/dcp-<solver>/SKILL.md).

## How the card(s) were checked

<Each card was written to a fixed format and verified in a container with the tested
versions (<binding>: <package> <version> on <runtime>): signatures taken from the installed
library; the minimal example run; a scratch program using every listed API form run;
non-obvious semantics checked on tiny models; each Efficient modelling claim checked against
the installed library, and dropped when it could not be confirmed.>
````
