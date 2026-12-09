# Aries in Rust (aries-solver)

The native API: Aries is written in Rust, and this crate is its library. What holds in every interface (concepts, outcomes, enumeration, shared pitfalls) is in [SKILL.md](../SKILL.md).

You create variables on a `Model`, enforce constraints built by free functions, move the model into a `Solver`, then call `solve`, `minimize` or `maximize`. Keep one rule in mind: **sums are `LinSum`s**: `Var + Var` does not compile, and an objective must be a single variable (or a scaled one).

## Contents
- [Install](#install) · [Quick start](#quick-start) · [Modelling](#modelling) · [Solving](#solving)
- [All solutions](#all-solutions) · [Common issues](#common-issues) · [Runnable examples](#runnable-examples)

## Install

Official: [repository](https://github.com/plaans/aries), [solver crate](https://github.com/plaans/aries/tree/595fccf/solver). The crates.io release 0.6.0 predates the `table`, `cumulative` and `has_value_in` constraints, so depend on the repository at a fixed commit:

```bash
cargo new my-model && cd my-model
cargo add aries-solver --git https://github.com/plaans/aries --rev 595fccfdf030e7f2cb5079f0fadba7ca658b2deb
cargo add serde_json              # only when the model reads an instance file
cargo run --release               # first build; prints "Hello, world!"
```

Use `--release`: a debug build is many times slower. Cargo needs network access to fetch the repository; for a sandbox without one, run `cargo vendor` once on a machine that has it and point `.cargo/config.toml` at the vendored directory. Rust 1.85 or newer (the crate uses edition 2024). Without a commit, `cargo add aries-solver` installs the older release.

## Quick start

Put this in `src/main.rs`. It schedules four tasks on one machine and minimises the end time.

```rust
use aries_solver::prelude::*;

fn main() {
    let durations = [5, 10, 15, 30];
    let precedences = [(0, 1), (0, 2), (1, 3), (2, 3)]; // (before, after)

    let mut model = Model::new();
    // one start variable per task; an Interval pairs it with a fixed duration and has an `end`
    let tasks: Vec<Interval> = durations
        .iter()
        .map(|&d| Interval::new_fixed_duration(model.new_variable(0, 100), d))
        .collect();
    for &(before, after) in &precedences {
        model.enforce(leq(tasks[before].end, tasks[after].start));
    }
    model.enforce(no_overlap(tasks.clone())); // one machine
    let makespan = model.new_variable(0, 100);
    model.enforce(eq_max(makespan, tasks.iter().map(|t| t.end)));

    let mut solver = Solver::new(model);
    match solver.minimize(makespan, SearchLimit::None) {
        Ok(Some((best, solution))) => {
            println!("makespan {best}");
            for (i, t) in tasks.iter().enumerate() {
                println!("task {i} starts at {}", solution.eval(t.start).unwrap());
            }
        }
        Ok(None) => println!("no schedule"),
        Err(_) => println!("limit reached, optimum not proven"),
    }
}
```

## Modelling

Source of every signature: [`expr.rs`](https://github.com/plaans/aries/blob/595fccf/solver/src/lang/expr.rs) (constructors), [`linear.rs`](https://github.com/plaans/aries/blob/595fccf/solver/src/lang/linear.rs) (`LinSum`), [`model_impl.rs`](https://github.com/plaans/aries/blob/595fccf/solver/src/model/model_impl.rs) (`Model`). The numeric types and their conversions are tabulated at the top of `expr.rs`. `use aries_solver::prelude::*;` brings in all of them, except the items marked *path* below.

| Need | API |
|---|---|
| integer in a range | [`model.new_variable(lo, hi)`](https://github.com/plaans/aries/blob/595fccf/solver/src/model/model_impl.rs) returns a `Var` |
| 0/1 variable and its literal | `model.new_variable(0, 1)`, then `.geq(1)` is the literal "true" |
| optional variable | `model.new_optional_variable(lo, hi, presence_lit)`; `solution.eval(v)` is `None` when absent |
| sum, scaling | `LinSum::zero() + x + y * 3 - 2`, or `iter.map(..).sum::<LinSum>()` (annotate the type); on one variable `x * 3`, `x + 1`, `x - 1` and `x * 3 + 2` work and give a term that converts to a `LinSum` |
| `==`, `!=`, `<=`, `>=`, `<`, `>` | [`eq`, `neq`, `leq`, `geq`, `lt`, `gt`](https://github.com/plaans/aries/blob/595fccf/solver/src/lang/expr.rs)`(a, b)`, each taking anything that converts to a `LinSum` (a `Var`, an `IntCst`, a `LinTerm` or a `LinSum`, on either side); also `sum.leq(k)`, `sum.eq(k)` |
| post a constraint | `model.enforce(constraint)` |
| turn a sum into one variable | `sum.reify([], &mut model)` returns a `LinTerm` |
| all different | `all_different(iter)`, an iterator or `Vec` of `Var`s or `LinSum`/`LinTerm` expressions: `all_different(queens.iter().map(|&q| q + 1))` |
| `a * b == c` | `eq_mul(c, a, b)` on `Var`s |
| `c == max(..)`, `c == min(..)` | `eq_max(c, iter)`, `eq_min(c, iter)` |
| element, `array[i]` with a 0-based variable index (*path*) | `aries_solver::lang::constraints::Element`: one option per index, `add_option(model.reify(eq(i, k)), value)`, then `element.enforce_eq(LinTerm::from(result), &mut model)` |
| allowed tuples (*path*) | `in_table(vars, Arc::new(table))` with `aries_solver::lang::constraints::Table` (`Table::new(cols)`, `push_line(&[..])`) |
| variable takes one of some values | `has_value_in(var, values)` |
| tasks on one machine | `no_overlap(intervals)` (an `Interval` is `Clone`; its `start`, `duration` and `end` fields are `VarCst`s, usable in `leq`, `eq_max` and `solution.eval`) of `Interval::new_fixed_duration(start, d)`, or `Interval::new(start, duration, end)` |
| resource with capacity (*path*) | `Cumulative::new(capacity, pulses)` with `Pulse { present, start, end, consumption }` from `aries_solver::lang::constraints` |
| clause, implication | `or([l1, l2])`, `and([..])`, `implies(a, b)`, `!lit` |
| literal for a constraint | `model.reify(constraint)` returns a `Lit` (true exactly when the constraint holds) |
| constraint only when a literal holds | `model.enforce_if(lit, constraint)` |
| literal as 0/1, to count them | `bool2int(lit, &mut model)` returns a `LinTerm` |
| minimise / maximise | `solver.minimize(term, limit)`, `solver.maximize(term, limit)`, `term` a `Var` or `x * k + c` |
| read a data file | none built in; use `serde_json` (see the examples: sizes taken from the data) |

[`globals-tour`](../assets/rust/globals-tour/README.md) runs every row marked with a path or a global. Constants of the model are `IntCst` (`i32`).

**Linear programming.** The LP reasoner is off by default and helps linear optimisation such as knapsack. Call `aries_solver::reasoners::lp::LP_ENABLE.set(true)` once, before the first `Solver::new`, or run with `ARIES_LP_ENABLE=true`.

## Solving

Outcomes are the `Result` values in [SKILL.md](../SKILL.md#solving). `SearchLimit::None`, `SearchLimit::duration_secs(10.0)`, `SearchLimit::NumConflicts(n)` and `SearchLimit::NumDecisions(n)` are the limits; the solve methods take one.

- Read values with `solution.eval(var)`, which is `Option<IntCst>`, and `solution.eval(lit)`, which is `Option<bool>`; `None` means the variable is absent.
- To keep the solutions found before a limit, use `minimize_with_callback(term, |value, solution| .., limit)` (and `maximize_with_callback`), called at each improvement.
- Errors are panics on stderr. `solver.print_stats()` writes to stdout.
- `Solver::new(model)` consumes the model. After `minimize`, `maximize` or any assumption-based call, the solver cannot `enforce` or `enumerate` again; after plain `solve`, call `solver.reset_search()` first.

## All solutions

```rust
let mut solver = Solver::new(model);
let solutions: Vec<Vec<IntCst>> = solver.enumerate(&[x, y], SearchLimit::None).unwrap();
```

`enumerate` returns `Ok(vec![])` when there is no solution, and blocks each assignment of the listed variables; `enumerate_with(&vars, |domains| .., limit)` calls you at each one. List exactly the variables you report. For all optimal solutions, [`all-optimal-solutions`](../assets/rust/all-optimal-solutions/README.md) proves the optimum, rebuilds the model, enforces `eq(objective, best)` and enumerates.

## Common issues

| Problem | Likely cause | Fix |
|---|---|---|
| `the trait bound Var: IntoIntCst is not satisfied` | `x + y` on two `Var`s | `LinSum::zero() + x + y` |
| `minimize` rejects a `LinSum` | the objective must be a `LinTerm` | `sum.reify([], &mut model)` before `Solver::new` |
| infeasible although feasible | a value beyond ±715 827 882 is out of range, silently | keep products and domains smaller, or build with `features = ["i64"]` |
| panic `assertion left == right failed ... dl(4)` | `enforce` or `enumerate` on a solver that already optimised | rebuild the model, use a fresh solver |
| panic `Parameter ARIES_LP_ENABLE is already initialized` | `LP_ENABLE.set` after a solver was created, or twice | call it once, first; or set the environment variable |
| a 1 s limit takes seconds | the limit is checked between decisions, not inside propagation | use a smaller model, or allow overrun |
| the same answer is listed twice | an auxiliary variable is in the list given to `enumerate` | list only reported variables |
| unresolved import `Cumulative`, `Table`, `in_table`, `has_value_in` | the crates.io release 0.6.0 does not have them | depend on the repository commit ([Install](#install)) |
| no abs, mod, div, count, circuit | not in the constraint language | see [SKILL.md](../SKILL.md#modelling) |

## Runnable examples

- [satisfy-colouring](../assets/rust/satisfy-colouring/README.md): reading a JSON file, `neq`, `solve`
- [infeasible-sums](../assets/rust/infeasible-sums/README.md): `Ok(None)` for infeasible
- [maximise-production](../assets/rust/maximise-production/README.md): `reify`, `maximize`
- [minimise-colours](../assets/rust/minimise-colours/README.md): `eq_max`, objective `top + 1`
- [minimise-partition](../assets/rust/minimise-partition/README.md): an absolute value, `minimize`
- [all-solutions](../assets/rust/all-solutions/README.md): `enumerate`
- [all-optimal-solutions](../assets/rust/all-optimal-solutions/README.md): optimum, rebuild, enumerate
- [scheduling-makespan](../assets/rust/scheduling-makespan/README.md): `Interval`, `no_overlap`
- [globals-tour](../assets/rust/globals-tour/README.md): element, table, product, minimum, cumulative, reification
