# Aries (Rust) — Rust, lazy clause generation CP solver (crate `aries-solver`, repository commit 595fccf)

## Minimal working example (knapsack)
```rust
use aries_solver::prelude::*;
fn main() {
    let (values, weights, capacity) = ([6, 10, 12], [1, 2, 3], 5);
    let mut model = Model::new();
    let x: Vec<Var> = (0..values.len()).map(|_| model.new_variable(0, 1)).collect();
    let profit = model.new_variable(0, values.iter().sum());
    model.enforce(leq(x.iter().zip(weights).map(|(&v, w)| v * w).sum::<LinSum>(), capacity));
    model.enforce(eq(profit, x.iter().zip(values).map(|(&v, c)| v * c).sum::<LinSum>()));
    let mut solver = Solver::new(model);
    if let Ok(Some((best, sol))) = solver.maximize(profit, SearchLimit::None) {
        println!("{} {:?}", best, x.iter().map(|&v| sol.eval(v).unwrap()).collect::<Vec<_>>());
    }
}
```

## API
Depend on the repository, not crates.io 0.6.0 (it lacks `Cumulative`, `Pulse`, `Table`, `in_table`, `has_value_in`). Post every constraint with `model.enforce(c)`. `Cumulative`, `Pulse`, `Element`, `Table` need `use aries_solver::lang::constraints::{..};`.
- **Decision variables:** `model.new_variable(lb, ub)` → `Var` (inclusive; bounds within ±715827882, else panic); Boolean: `model.new_variable(0, 1)` with literal `b.geq(1)`, negation `!lit`; `x.leq(k)`, `x.geq(k)` (literals); arrays: `(0..n).map(|_| model.new_variable(lb, ub)).collect::<Vec<_>>()`; terms `x * 3`, `x + 1`; sums `LinSum::zero() + x - y * 3`, `it.map(..).sum::<LinSum>()` (`Var + Var` does not compile)
- **Logic constraints:** `or([l1, l2])`, `and([..])`, `implies(a, b)` (on `Lit`s); `model.reify(c)` → `Lit` (l ⇔ c); `model.enforce_if(l, c)` (l ⇒ c); `bool2int(l, &mut model)` → `LinTerm` (0/1)
- **Arithmetic constraints:** `eq`, `neq`, `leq`, `geq`, `lt`, `gt` `(a, b)` with `Var`, int, term or `LinSum` on either side; `eq_mul(z, x, y)` (z = x·y, `Var`s); `eq_max(m, xs)`, `eq_min(m, xs)`
- **Other constraints:**
  - counting: `all_different(xs)` (`Var`s or terms: `q.iter().map(|&v| v + 1)`)
  - indexing/extensional: `in_table(vars, Arc::new(table))` with `let mut table = Table::new(cols); table.push_line(&[..]);`; `has_value_in(x, [v1, v2])`; element r = a[i] (0-based): `let mut e = Element::new();`, per k `e.add_option(model.reify(eq(i, k)), a_k);`, then `e.enforce_eq(LinTerm::from(r), &mut model)` (i must hit an option)
  - scheduling: `Interval::new_fixed_duration(start, d)` (`.start`, `.end` usable in `leq`, `eq_max`); `Interval::new(start, dur, end)`; `no_overlap(intervals)` (touching allowed); `Cumulative::new(cap, vec![Pulse { present: Lit::TRUE, start: s.into(), end: (s + d).into(), consumption: c }])`
- **Objectives and solving:** `let mut solver = Solver::new(model);` (consumes the model); `solver.maximize(obj, SearchLimit::None)` (or `minimize`; `obj`: a `Var` or `x * k + c`, not a `LinSum`) → `Ok(Some((best, sol)))` proven optimum (`best` is the objective's own value), `Ok(None)` infeasible, `Err(_)` limit hit; `solver.solve(limit)` → `Ok(Some(sol))` / `Ok(None)`; `SearchLimit::duration_secs(10.0)`; `sol.eval(v)` → `Option<i32>`, `sol.eval(lit)` → `Option<bool>`; `solver.enumerate(&[x, y], limit)` → `Ok(Vec<Vec<i32>>)` (list only the reported variables; panics on a solver that has optimised)

## Efficient modelling
Once the model is correct, these often help Aries (lazy clause generation):
- **LP:** `aries_solver::reasoners::lp::LP_ENABLE.set(true)` once per process, before `Solver::new` (off by default), adds a simplex relaxation of the linear rows.
- **Scheduling:** `no_overlap(intervals)` runs edge finding; `Cumulative` expands to reified pairs, so for capacity 1 `no_overlap` is the stronger form.
- **Differences:** two-variable `leq(a, b + k)` (`leq(i.end, j.start)`, `leq(x[i], x[i + 1])`) are difference-logic edges.
- **Booleans:** 0/1 `Var`s with `.geq(1)`: `bool2int` reuses the variable. `model.reify(c)` posts both directions, `model.enforce_if(l, c)` only `l ⇒ c`.
- **Lookups:** `in_table` adds a literal per row, `Element` a selector per option, so both grow with their size; `has_value_in` is one clause per gap.
- **Makespan:** `eq_max(m, ends)` adds a max propagator; when `m` is minimised, `leq(end, m)` per task gives the same optimum.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://github.com/plaans/aries/blob/595fccf/solver/README.md
