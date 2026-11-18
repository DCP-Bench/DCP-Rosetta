# aries_rust: how this integration realises the submission contract

Read [the submission contract](../../CONTRACT.md) first; this file only says how Aries in
Rust expresses it. Runner: [run.py](run.py), which compiles [rust/main.rs](rust/main.rs)
with the submission spliced in and runs the binary. The harness is the `dcp_aries`
library, [rust/driver/src/lib.rs](rust/driver/src/lib.rs): it defines `Instance`,
`Outputs` and `run`, which owns solving, enumeration and printing. It wraps no part of
Aries's modelling API.

## Submission file

One Rust file, `model.rs`. `main.rs` is

```rust
use dcp_aries::prelude::*;
include!("/input/model.rs");
fn main() { dcp_aries::run(build); }
```

so the file is a list of items (functions, structs, consts) in the root of a binary crate
that has already glob-imported the prelude: `Instance`, `Outputs`, `Node`, `IntoNode`,
`Dir`, the whole of `aries_solver::prelude::*` (`Model`, `Var`, `Lit`, `LinSum`, `LinTerm`,
`IntCst`, `Solution`, `SearchLimit`, `INT_CST_MAX`, and the constraint constructors `eq`,
`neq`, `leq`, `geq`, `lt`, `gt`, `or`, `and`, `implies`, `all_different`, `no_overlap`,
`alternative`, `eq_mul`, `eq_max`, `eq_min`, `bool2int`, `in_table`, `has_value_in`), the
`aries_solver` crate, `serde_json::Value` and `json!`. Anything not in the prelude must be
reached by full path through `aries_solver::...`, for example
`aries_solver::lang::constraints::{Cumulative, Pulse, Table, Element}`; everything else
must come from `std`. No other crate is linked.

## Entrypoint

```rust
fn build(inst: &Instance, model: &mut Model) -> Outputs
```

`model` is `aries_solver::model::Model<String>` itself (the prelude's `Model`); create
variables on it and post constraints with `model.enforce(..)`, using Aries's own
constructors. `Outputs` is the driver's holder of the declared outputs and the objective.
`run` calls `build` once to solve. For an optimisation it calls `build` a second time on a
fresh `Model` to enumerate (see [Solving](#solving)), so **`build` must be deterministic**:
the same instance must produce the same variables and constraints in the same order.

## Instance

`inst` wraps the instance JSON. Its accessors panic, naming the field and the value found,
instead of defaulting; integers must fit in `i32`; arrays are `Vec`s, 0-based:

| Accessor | Returns |
| --- | --- |
| `inst.int(k)` / `inst.int_or(k, fallback)` | `i32` |
| `inst.size(k)` | `usize` (a nonnegative int) |
| `inst.flag(k)` | `bool` (a JSON Boolean) |
| `inst.ints(k)` / `inst.flags(k)` / `inst.strings(k)` | `Vec<i32>` / `Vec<bool>` / `Vec<String>` |
| `inst.matrix(k)` | `Vec<Vec<i32>>` (rows may differ in length) |
| `inst.cube(k)` | `Vec<Vec<Vec<i32>>>` |
| `inst.len(k)` | length of an array field |
| `inst.has(k)` / `inst.keys()` | presence / sorted field names |
| `inst.get(k)` | the raw `&serde_json::Value`, for any other shape |

A panic ends the process nonzero, reported as status `error` with the panic message in the
run's stderr.

## Outputs

Return an `Outputs` holding the declared outputs:

```rust
let mut out = Outputs::new();
out.put("x", xs);   // Var, Lit, i32, bool, Node, Vec<T>, &[T] or &Vec<T> of these
out
```

Nested `Vec`s give nested arrays. A `Var` renders as an integer, a `Lit` as `true`/`false`
(make one with `let b: Lit = model.new_bvar("name").into();`), `i32`/`bool` constants
verbatim. An output must be a present (non-optional) variable: the driver panics when a
declared `Var` or `Lit` has no value in the solution. `put` panics on a repeated name;
an `Outputs` with no outputs is an `error`. A declared name missing from the outputs is
only a warning on stderr from the harness, so the evaluator, not the run, rejects it. A
`LinTerm` or `LinSum` (`x * 2`, `LinSum::zero() + x + y`) is not an output: tie it to a
fresh `Var` with `eq`.

**Wide values.** Aries's variable bounds are limited to `[-INT_CST_MAX, INT_CST_MAX]` with
`INT_CST_MAX = i32::MAX / 3 = 715827882`; a larger bound makes `new_variable` panic with
`Variable bounds [..] exceeds maximum values`. There is no wide-value mechanism, so an
output that can exceed that range cannot be carried and `build` has to refuse it.

## Objective

`out.minimize(term)` or `out.maximize(term)`, where `term` is anything `Into<LinTerm>`: a
`Var`, or a scaled variable plus a constant (`x * 3 + 2`). A `LinSum` of several variables
is not a `LinTerm`; tie it to a `Var` with `eq` and pass the variable.

The term's value is the objective the runner reports, on every solution and incumbent:
the driver reads it from the solution (Aries neither scales nor negates it, also under
`maximize`), so it must be the problem's own value, constant terms included. Declare it on
every `build` call (the enumeration pass reads the objective from the second call's `Outputs`).

## Solving

- `run` uses `Solver::new(model)`: Aries's default configuration and brancher, a single
  thread; the submission cannot change them.
- With an objective it calls `minimize_with_callback` / `maximize_with_callback` with the
  remaining budget as `SearchLimit::Deadline`. `Ok(Some((best, solution)))` is the proven
  optimum and is the first solution; `Ok(None)` is `unsat`; an `Err` (the deadline reached
  before the optimum was proven) is `timeout`, and no solution is emitted, even though
  improving solutions were found. The callback reports each improving solution as an
  `incumbent` (objective, seconds since the search began).
- A solver that has optimised cannot be reused for enumeration (Aries asserts on its
  decision level), so the driver builds a fresh `Model` by calling `build` again, enforces
  `objective == optimum` and enumerates on that. This is why `build` must be deterministic.
- Enumeration calls `solve` with the remaining budget. After each solution it calls
  `reset_search` and enforces a clause (`or(clause)`) over the declared `Var` leaves (each
  must be below or above its reported value) and `Lit` leaves (each must flip); constant
  leaves are not part of it. Solutions are de-duplicated on the declared leaves. `Ok(None)`
  is exhaustion (`complete`, or `unsat` when nothing was reported); an `Err` is `timeout`;
  it stops at `limit` once enough are out. With only constant leaves, one solution is
  `complete`.
- The budget is `execution_timeout`, counted from the binary's start (so `build` spends
  it). Aries checks a `SearchLimit::Deadline` between decisions, so a model whose
  propagation is heavy can overshoot a short limit by seconds. The runner kills a binary
  still running 15 s after the budget and reports `timeout`; a nonzero exit (a panic) is
  `error`.

## Compilation

Yes. One `rustc --edition 2024 -C opt-level=2 -C codegen-units=1` invocation on `main.rs`,
linked against the prebuilt `libdcp_aries.rlib` and its dependencies (no Cargo, no
network). Budget: `compilation_timeout` (default 120 s); a failure or overrun is
`compilation_error` with rustc's output on stderr. The binary then has `execution_timeout`
(see [Solving](#solving)).

## Environment

Image `dcp-eval/aries_rust:v1`: Rust 1.98.1 (`rustc` and `cargo` on `PATH` under
`/usr/local/cargo/bin`), `aries-solver` 0.6.0-dev at commit `595fccf` of
`github.com/plaans/aries` (the repository's master, not the crates.io 0.6.0 release, which
lacks `Cumulative`, `Pulse`, `Table`/`in_table` and `has_value_in`), `serde_json` 1.0.151 as
the JSON library (reached through the prelude's `Value` and `json!`), Python 3.11.2 for the
runner. The harness crate and all its dependencies were built once at image build
(Cargo.lock committed, `--locked`, edition 2024) and kept only as
`/opt/rust/libdcp_aries.rlib` plus `/opt/rust/deps/*.rlib` and proc-macro `.so` files. The
Cargo registry and target directory were removed and the image has no `git`, so no crate
can be fetched or rebuilt; submissions never need them, because `rustc` links only against
those prebuilt artifacts. Aries needs no licence. The evaluator runs the container with no
network, a read-only root file system, user 65534, `HOME=/tmp`, a 512 MiB writable `/tmp`
and `/input` read-only. For an ad hoc build, override the entrypoint and run the runner's
`rustc` command (`RUSTC` in [run.py](run.py)) with the file mounted at `/input/model.rs`:
`docker run --rm --network none -v $PWD/model.rs:/input/model.rs:ro --entrypoint sh
dcp-eval/aries_rust:v1 -c 'rustc --edition 2024 /opt/rust/main.rs -o /tmp/c --extern
dcp_aries=/opt/rust/libdcp_aries.rlib -L dependency=/opt/rust/deps'`.

## Traps

- **No `fn main`**, and no `#![...]` crate attributes or `//!` doc comments: the file is
  `include!`d next to the harness's `main`.
- **No `extern crate` or new dependencies**: only `dcp_aries` is passed to rustc. Prelude
  names need no `use`; reach other Aries items through `aries_solver::...`.
- **Do not print to stdout** (`println!`): the binary's stdout is the runner protocol. Use
  `eprintln!` for logs.
- **`Var + Var` is not defined.** Build a linear sum from `LinSum::zero() + x + y` (or
  `iter.sum::<LinSum>()`), then compare with `eq`, `leq`, `geq` (free functions taking
  `impl Into<LinSum>`) or the `.eq/.leq/.geq` methods of `LinSum`.
- **The objective must be a `LinTerm`** (a `Var`, or `x * k + c`), not a `Lit` or a sum of
  variables; tie a sum to a fresh `Var`.
- **`build` must be deterministic**: it runs twice for an optimisation (no randomness,
  no clock, no hash-map iteration order).
- **Outputs must be present variables**: an optional variable (one with a presence
  literal) that can be absent makes the driver panic when it is output.
- **Variable bounds stop at 715827882** (`INT_CST_MAX`): `new_variable` panics beyond it,
  so size every domain and big-M from the data and keep it inside that range.

## Example

The pilot fixture [tests/fixtures/model_aries.rs](../../../tests/fixtures/model_aries.rs)
(instance fields `n`, `optimize`; outputs `x`, `y`):

```rust
fn build(inst: &Instance, model: &mut Model) -> Outputs {
    let n = inst.int("n");
    let x = model.new_variable(0, n);
    let y = model.new_variable(0, n);
    let mut out = Outputs::new();
    out.put("x", x);
    out.put("y", y);
    if inst.flag("optimize") {
        model.enforce(geq(LinSum::zero() + x + y, n));
        let total = model.new_variable(0, 2 * n);
        model.enforce(eq(total, LinSum::zero() + x + y));
        out.minimize(total);
    } else {
        model.enforce(eq(LinSum::zero() + x + y, n));
    }
    out
}
```
