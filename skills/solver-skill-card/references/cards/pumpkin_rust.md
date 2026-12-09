# Pumpkin (Rust) — Rust, lazy clause generation constraint solver

## Minimal working example (knapsack)
```rust
use std::ops::ControlFlow;
use pumpkin_solver::{Solver, conflict_resolvers::resolvers::ResolutionResolver, core::{DefaultBrancher, termination::Indefinite, optimisation::{OptimisationDirection, linear_sat_unsat::LinearSatUnsat}, results::{OptimisationResult, ProblemSolution, SolutionReference}}};
fn main() {
    let (values, weights, capacity) = (vec![6, 10, 12], vec![1, 2, 3], 5);
    let mut solver = Solver::default();
    let x: Vec<_> = (0..values.len()).map(|_| solver.new_literal()).collect();
    let profit = solver.new_bounded_integer(0, values.iter().sum());
    let tag = solver.new_constraint_tag();
    solver.add_constraint(pumpkin_solver::boolean_less_than_or_equals(weights, x.clone(), capacity, tag)).post();
    solver.add_constraint(pumpkin_solver::boolean_equals(values, x.clone(), profit, tag)).post();
    let (mut brancher, mut termination, mut resolver) = (solver.default_brancher(), Indefinite, ResolutionResolver::default());
    let callback = |_: &Solver, _: SolutionReference, _: &DefaultBrancher, _: &ResolutionResolver| -> ControlFlow<()> { ControlFlow::Continue(()) };
    if let OptimisationResult::Optimal(s) = solver.optimise(&mut brancher, &mut termination, &mut resolver, LinearSatUnsat::new(OptimisationDirection::Maximise, profit, callback)) {
        println!("{} {:?}", s.get_integer_value(profit), x.iter().map(|l| s.get_literal_value(*l)).collect::<Vec<_>>());
    };
}
```

## API
Every constraint is `solver.add_constraint(pumpkin_solver::name(args, tag)).post();`, with `tag = solver.new_constraint_tag()`; the constraint functions are at the crate root (no `constraints` module), and `.post()` returns `()` (nothing to unwrap).
- **Decision variables:** `solver.new_bounded_integer(lb, ub)` → `DomainId`; `solver.new_literal()` → `Literal` (`use pumpkin_solver::core::variables::{DomainId, Literal};`); arrays: `(0..n).map(|_| solver.new_bounded_integer(0, 9)).collect::<Vec<DomainId>>()` (name the type); `!lit`; `v.scaled(c)` (a term; needs `use pumpkin_solver::core::variables::TransformableVariable`)
- **Logic constraints:** `clause(lits, tag)` (OR, `lits: Vec<Literal>`; `solver.add_clause` takes predicates, not literals); `conjunction(lits, tag)` (AND); `.reify(lit)` (lit ⇔ c) or `.implied_by(lit)` (lit ⇒ c) instead of `.post()`
- **Arithmetic constraints:** `equals(terms, k, tag)`; `less_than_or_equals(terms, k, tag)`; `not_equals(terms, k, tag)` (`terms`: `Vec` of `v.scaled(c)`, no zero coefficients: panics); `boolean_less_than_or_equals(weights, lits, k, tag)`; `boolean_equals(weights, lits, var, tag)`; `times(x, y, z, tag)` (z = x·y); `maximum(xs, m, tag)`
- **Other constraints:**
  - counting: `all_different(xs, tag)`
  - indexing/extensional: `element(idx, xs, value, tag)` (0-based); `table(xs, rows, tag)`
  - scheduling: `cumulative(starts, durations, demands, capacity, tag)`
- **Objectives and solving:** `solver.optimise(&mut brancher, &mut termination, &mut resolver, LinearSatUnsat::new(OptimisationDirection::Minimise, obj, callback))` → `OptimisationResult::Optimal(s)`; satisfaction: `let res = solver.satisfy(&mut brancher, &mut termination, &mut resolver);` → `SatisfactionResult::Satisfiable(r)`, `r.solution()` (bind to a local or end `if let`/`match` with `;` so temporaries drop before `resolver`); values: `s.get_integer_value(v)`, `s.get_literal_value(l)` (needs `ProblemSolution`)

## Efficient modelling
Once the model is correct, these often help Pumpkin:
- **Scheduling:** `disjunctive_strict(tasks, tag)` (`ArgDisjunctiveTask { start_time, processing_time }`) posts lb/ub edge-finding; `cumulative(..)` uses time-tabling.
- **Linear:** `less_than_or_equals(terms, k, tag)` and `boolean_less_than_or_equals(w, lits, k, tag)` are one propagator; `equals` posts two for 3+ terms.
- **`all_different`:** decomposes into pairwise `binary_not_equals` (no Hall pruning); aggregate bounds can add strength.
- **`table`:** a literal per row, so it grows with the table.
- **Domains:** tight `new_bounded_integer(lb, ub)`; `new_sparse_integer(vec![..])`.
- **Reification:** `.implied_by(b)` posts b ⇒ c only; `.reify(b)` also posts ¬b ⇒ ¬c.
- **Symmetry/implied:** for items identical in data and role, `solver.add_constraint(pumpkin_solver::less_than_or_equals(vec![a.scaled(1), b.scaled(-1)], 0, tag)).post()` orders them; aggregate bounds go the same way.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://docs.rs/pumpkin-solver/0.5.0/pumpkin_solver/
