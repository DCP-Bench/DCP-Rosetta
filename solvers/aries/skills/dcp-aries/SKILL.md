---
name: dcp-aries
description: Aries, a constraint programming solver written in Rust (crate aries-solver) with lazy clause generation, optional variables, linear, scheduling and global constraints, and proven optimisation. Use when writing, debugging or explaining a constraint, scheduling or optimisation model with Aries in Rust, or when the user has chosen Aries.
license: Apache-2.0
compatibility: "Rust: cargo and rustc 1.85 or newer (tested with 1.98.1), aries-solver from the plaans/aries repository at a fixed commit (MIT OR Apache-2.0), network access or vendored crates to build. The crates.io release 0.6.0 lacks the cumulative, table and has_value_in constraints used here."
metadata:
  domain: constraint-programming
  solver: aries
  paradigm: cp
  interfaces: "rust"
---

# Aries

Aries is a constraint programming solver with lazy clause generation, written in Rust by Arthur Bit-Monnot and colleagues at LAAS-CNRS, built for planning and scheduling and general enough for other combinatorial problems. You create integer variables in a `Model`, enforce constraints written with free functions (`eq`, `leq`, `all_different`, `no_overlap`, ...), hand the model to a `Solver`, then solve, minimise or maximise. Keep one rule in mind: **every expression is a linear sum**, and `Var + Var` does not compile; build sums as `LinSum::zero() + x + y`.

## Pick an interface

Read this file, then the interface file for your language.

| | Rust |
|---|---|
| Read | [interfaces/rust.md](interfaces/rust.md) |
| Package | `aries-solver` (lib name `aries_solver`), native API |

The solver also has a FlatZinc front end (`aries_fzn`, experimental) and planning front ends; they are not covered here.

## Contents
- [Modelling](#modelling) · [Solving](#solving) · [All solutions](#all-solutions)
- Per language: [Rust](interfaces/rust.md); sources in [sources.md](sources.md)

## Modelling

Official: [repository](https://github.com/plaans/aries), [solver README](https://github.com/plaans/aries/blob/595fccf/solver/README.md). The exact calls are in the interface file.

Variables are integers with a bounded domain; a Boolean is a 0/1 integer, and a literal (`Lit`) is a comparison of a variable with a constant, such as `x <= 3`. Values must stay within about ±715 million. A variable can be *optional*: present only when a literal holds, which is how Aries models alternative resources and flexible scheduling.

Aries offers linear (in)equalities (`eq`, `neq`, `leq`, `geq`, `lt`, `gt`), `all_different`, `element`, `table`, `cumulative`, `no_overlap` over intervals, products, `eq_max` and `eq_min`, `has_value_in`, clauses and implications over literals, and reification of any of them into a literal.

There is no modulo, division, absolute value, count or circuit constraint. Write `a == k*q + r` with `0 <= r < k` for modulo, bound an absolute value from below by both signs and minimise it, and count with `bool2int` over reified literals.

**Counting distinct values (for example the number of colours).** Give each value a variable in `0..=n-1`, take the maximum into one variable `top` with `eq_max`, and minimise `top + 1`.

**Readable models.** Write for a student reading the model for the first time, in the words of the problem statement, not of the API:

- a doc comment that states the problem in a sentence or two;
- a comment on each input field, saying what it holds (`weights[i]: the weight of item i`);
- a comment on each decision variable, saying what it means (`take[i]` is 1 when item i is packed);
- a comment on each group of constraints and on the objective;
- the plainest expression that says it: `.sum()` over an iterator rather than a loop of `+=`, `all_different` and `no_overlap` rather than pairwise `neq`.

**State the objective as the quantity the problem asks for**, in its natural direction (`maximize` for a profit, `minimize` for a cost), rather than a rescaled or negated stand-in. Aries returns the value of the expression you pass to `minimize` or `maximize` unchanged (also for `maximize`), so `minimize(top + 1, ..)` reports the number of colours.

## Solving

Optimising returns a result, never a status code:

| Result of `solve` | Meaning |
|---|---|
| `Ok(Some(solution))` | a solution was found |
| `Ok(None)` | proven: no solution |
| `Err(Exit::Interrupted)` | a search limit was hit; nothing is proven |

| Result of `minimize` / `maximize` | Meaning |
|---|---|
| `Ok(Some((value, solution)))` | proven optimal |
| `Ok(None)` | proven infeasible |
| `Err(Exit::Interrupted)` | the limit was hit: the optimum is not proven, and the solutions found so far are visible only through the `*_with_callback` variants |

A time limit is a `SearchLimit`; it is only checked between decisions, so a large model can overrun it.

## All solutions

`Solver::enumerate` lists the values of the variables you give it and blocks each assignment of those variables only, so give exactly the variables you report: auxiliary variables listed there repeat the same answer.

**All optimal solutions.** A solver that has optimised cannot be reused. Prove the optimum on one solver, rebuild the model, enforce that the objective equals the optimum, and enumerate on a fresh solver.

## Common issues

| Problem | Likely cause | Fix |
|---|---|---|
| `Var: IntoIntCst is not satisfied` on `x + y` | `Var + Var` is not defined | `LinSum::zero() + x + y`, or `.sum::<LinSum>()` over an iterator |
| infeasible although feasible | a value beyond ±715 827 882 (a large product, a large domain) is silently out of range | keep every domain and product within the range, or enable the `i64` feature of the crate |
| panic `assertion left == right failed: dl(4) / dl(0)` | `enforce` or `enumerate` on a solver that already optimised | rebuild the model and use a fresh solver |

More in the interface file.

## Further reading

- Repository and README: <https://github.com/plaans/aries>
- Solver README (an example of each kind of constraint): <https://github.com/plaans/aries/blob/595fccf/solver/README.md>
- Model documentation: <https://github.com/plaans/aries/tree/595fccf/doc/src>
- Per language: [Rust](interfaces/rust.md)
