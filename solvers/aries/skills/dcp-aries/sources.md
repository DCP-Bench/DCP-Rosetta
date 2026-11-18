# Sources for `aries`

Existing skills: none found for the solver (`npx skills find aries` returns unrelated products; no `SKILL.md` in the repository or on GitHub for it).

## Shared (SKILL.md)

- <https://github.com/plaans/aries> (README, `solver/README.md`): what the solver is (lazy clause generation, optional variables, Apache-2.0 / MIT). Everything else in `SKILL.md` was checked in the Rust binding and is listed below.
- The FlatZinc front end (`aries_fzn`, "experimental") and the planning crates are named in the repository README; they are not covered and were not run.

## Rust (interfaces/rust.md)

Tested with aries-solver from <https://github.com/plaans/aries> at commit `595fccfdf030e7f2cb5079f0fadba7ca658b2deb` (master of 2026-11-16, crate version 0.6.0), Rust 1.98.1 in a container image, Linux with Docker. The crates.io release 0.6.0 (checked by compiling against it) has no `Cumulative`, `Pulse`, `Table`, `in_table` or `has_value_in`, so the skill pins the repository commit; `features = ["i64"]` was checked on that commit.

- `solver/src/lang/expr.rs`, `lang/ops.rs`, `lang/linear.rs`, `lang/constraints/`: the constructors, the numeric conversions (`Var + Var` is not defined; `LinSum::zero() + x + y` and `.sum::<LinSum>()` are), `Element`, `Cumulative`, `Table`, `Interval`. Every signature in the interface file was taken from these files and compiled in `assets/rust/globals-tour`.
- `solver/src/solver/solver_impl.rs`: `solve`, `minimize`, `maximize`, the `*_with_callback` variants, `enumerate`, `enumerate_with`, `SearchLimit`, `Exit::Interrupted`, `reset_search`.
- `solver/examples/knapsack.rs`: the remark that LP relaxation is critical on knapsack-like problems, and `LP_ENABLE.set(true)`; `solver/src/reasoners/lp/mod.rs` for `ARIES_LP_ENABLE`, off by default; `utils/env_param/src/lib.rs` for the panic when a parameter is set after it was read.
- `solver/README.md`: the scheduling example the quick start is adapted from.

Verified by running:

- Each example under `assets/rust/` builds and prints its expected line in a `rust:1.98.1-slim-bookworm` container.
- A limit returns `Err(Exit::Interrupted)`, also from `minimize_with_callback`; a 1 s limit on a model with about 1 800 reified differences took 4 to 6 s to return, because the limit is checked between decisions.
- `INT_CST_MAX` is 715 827 882 and a product of 90 000 by 90 000 reports no solution without an error; with `features = ["i64"]` the same model returns 8 100 000 000.
- After `maximize`, `reset_search` followed by `enforce` panics with `assertion left == right failed ... dl(4) ... dl(0)`; a fresh model with `eq(objective, best)` enumerates correctly.
- `enumerate(&[x], ..)` returned 3 assignments and `enumerate(&[x, aux], ..)` returned 9 on the same model.
- `LP_ENABLE.set(true)` after a `Solver` exists panics with `Parameter ARIES_LP_ENABLE is already initialized`; before it, it works.
