# Pindakaas (Rust) — Rust, SAT-based encoder for Boolean, integer and linear constraints (CaDiCaL), satisfaction only

## Minimal working example (SEND+MORE=MONEY)
```rust
use pindakaas::{ClauseDatabaseTools, solver::{Solver, SolveResult, cadical::Cadical}, constraint::linear::{Comparator, LinExp, Linear, LinearEncoder}, decision::integer::IntVar};
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut s = Cadical::default();
    let x: Vec<IntVar> = (0..8).map(|_| IntVar::new(0..=9)).collect();
    let coef = [1000, 91, -90, 1, -9000, -900, 10, -1];
    let mut e = LinExp::default();
    for (xi, c) in x.iter().zip(coef) { e += LinExp::from(xi.clone()) * c; }
    let enc: LinearEncoder = LinearEncoder::default();
    s.encode(&Linear::new(e, Comparator::Equal, 0), &enc)?;
    for v in 0..=9 {
        let eq: Vec<_> = x.iter().map(|xi| xi.equals(&mut s, v)).collect::<Result<_, _>>()?;
        for i in 0..8 { for j in i + 1..8 { s.add_clause([!eq[i], !eq[j]])?; } }
    }
    for i in [0, 4] { let z = x[i].equals(&mut s, 0)?; s.add_clause([!z])?; }
    if let SolveResult::Satisfied(sol) = s.solve() {
        println!("{:?}", x.iter().map(|xi| xi.value(&sol)).collect::<Vec<_>>());
    }
    Ok(())
}
```

## API
Solver `s = Cadical::default()` is also the clause database; every encoding call returns a `Result` (`Err` = already unsatisfiable), so use `?` or `.unwrap()`. Needs `ClauseDatabaseTools` in scope.
- **Decision variables:** `s.new_lit()` (Lit); `!l`; `IntVar::new(lo..=hi)` (no solver needed); `x.min()`, `x.max()`, `x.card()`; `BoolVal::Lit(l)` / `BoolVal::Const(b)`
- **Logic constraints:** `s.add_clause([l1, !l2])` (items `Lit` or `BoolVal`, OR)
- **Arithmetic constraints:** `let enc: LinearEncoder = LinearEncoder::default();` `s.encode(&Linear::new(e, Comparator::LessEq, k), &enc)` (`Equal`, `LessEq`, `GreaterEq`; `e: LinExp`, constant `k: i64`); `LinExp::default()`, `e += LinExp::from(lit)`, `LinExp::from(x.clone()) * c` (Lit or IntVar term, `+`, `-`, `+=`)
- **Reified comparisons on an IntVar:** `x.equals(&mut s, v)?`, `x.at_least(&mut s, v)?`, `x.at_most(&mut s, v)?` return a `BoolVal` literal (⇔ x = v / x ≥ v / x ≤ v); usable in clauses and `!`
- **Solving:** `s.solve()` → `SolveResult::Satisfied(sol)` (borrows `s`), `Unsatisfiable(_)`, `Unknown`; values: `sol.value(lit)` (needs `Valuation`), `x.value(&sol)`

## Efficient modelling
First write a correct model. Then make it fast for Pindakaas (clauses for CaDiCaL):
- **One `Linear`:** compare or sum IntVars in one `Linear::new(LinExp::from(x.clone()) - LinExp::from(y.clone()), Comparator::LessEq, -1)`, not clauses per value pair.
- **Tight domains:** smallest valid `IntVar::new(lo..=hi)`; each value costs literals.
- **Cardinality:** at-most/exactly-one as one `Linear` (`LessEq 1`/`Equal 1`) over literals, not pairwise `add_clause([!a, !b])`.
- **Reuse:** bind `let a = x.equals(&mut s, v)?` once, reuse `a` in all clauses.
- **Lookups:** `r = row[idx]` for data `row`: per `j`, `let a = idx.equals(&mut s, j)?; let b = r.equals(&mut s, row[j])?;` `s.add_clause([!a, b])?`; table: selector `t` per tuple, `Equal 1` over them, `[BoolVal::Lit(!t), x_c = value]` per column.
- **Symmetry:** interchangeable items: that `Linear` on `x_a - x_b`, `LessEq`, `0`.
- **Implied constraints:** extra `Linear` totals (Σ rows = Σ columns).
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://docs.rs/pindakaas/0.6.0/pindakaas/
