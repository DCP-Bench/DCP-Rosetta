# Efficient modelling evidence: aries_rust

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Sources: aries-solver 0.6.0-dev at commit 595fccf (`dcp-eval/aries_rust:v1`, source kept in the image at /usr/local/cargo/git/checkouts/aries-*/595fccf/, copied to scratch with `docker cp`; linked with `rustc --edition 2024 --extern aries_solver=/opt/rust/deps/libaries_solver-*.rlib -L dependency=/opt/rust/deps`).
- LP: solver/src/reasoners/lp/mod.rs (doc: continuous relaxation, dual simplex, disabled by default, `LP_ENABLE`); solver/src/solver/solver_impl.rs post_constraint (a linear row with at least 3 terms or unequal factors goes to the CP linear propagator and, with a mandatory enabler, to the LP); utils/env_param/src/lib.rs (`set` panics when the value was already set or read).
- Scheduling: lang/constraints/no_overlap.rs (pairwise exclusive choice plus NoOverlapPropagator, `PropagatorKind::default()` = EdgeFinding); lang/constraints/cumulative.rs (per pulse, per other pulse: reified `leq`, `gt`, `and`, `bool2int`: quadratic).
- Differences: solver_impl.rs post_constraint, LinearLeq with two variables and factors f, -f: `diff.add_half_reified_edge` (STN); one variable: a bound literal.
- Booleans: lang/expr.rs bool2int (reuses the variable for `b >= 1`, `1 - b` for `b <= 0`, else an auxiliary variable plus two implications); model/model_impl.rs reify_core (interned, full reification), `enforce_if` (half).
- Lookups: lang/constraints/table.rs (`half_reify(and(..))` per row, bound clauses per value; HasValueIn: one `or` per hole); lang/constraints/element.rs (at least one selector; selector => equality per option).
- Makespan: lang/constraints/max.rs (EqMax: `lhs >= item` per item plus the AtLeastOneGeq propagator).
- all_different (not in the card): all_different.rs is a pairwise `neq` decomposition.

## Claims check
- LP relaxation off by default, simplex over linear rows: confirmed (lp/mod.rs doc, post_constraint). Effect measured: 30-item knapsack, same model, maximize with a 60 s limit: `lp=false result=None time=60.00s`, `lp=true result=Some(Some(1198)) time=0.06s`; 10x10 assignment minimise: 0.25 s without, 0.02 s with. The full-API scratch model also runs with LP on. `set` twice panics (`Parameter ARIES_LP_ENABLE is already initialized`): confirmed, hence "once per process".
- no_overlap edge finding: confirmed (PropagatorKind default EdgeFinding). Cumulative reified pairs: confirmed (cumulative.rs). Measured, 14 tasks with release times, one machine, minimise makespan: no_overlap 0.00 s (optimum 89), `Cumulative` capacity 1 and a hand-made pairwise `or` of two reified `leq`: both no result in 60 s.
- Two-variable differences are STN edges: confirmed (solver_impl.rs).
- bool2int reuses the variable: confirmed (source; run: `bool2int(b.geq(1))` equals `LinTerm::from(b)`, `bool2int(b.leq(0))` is `-var2 + 1`; for `x >= 3` it creates a new variable). reify both directions / enforce_if one direction: confirmed (enumerate: reify gives exactly `y >= 5 <=> r`; `enforce_if(b, y <= 2)` gives b=1 only with y <= 2, b=0 with every y).
- Table literal per row, Element selector per option, has_value_in one clause per gap: confirmed (source; element run: index 0..5 with 3 options enumerates only 0, 1, 2; table and has_value_in enumerate the allowed rows/values).
- eq_max max propagator, `leq(end, m)` suffices when `m` is minimised: confirmed (max.rs; the combined run reaches the hand-checked optimum 19).
- Dropped (tested, no effect): "tight domains" (n = 9 single-machine model, horizon 10000 vs tight: cumul 0.47 s vs 0.48 s, pairwise 0.37 s vs 0.36 s); redundant sum for all_different (4x4 magic square: 1.14 s plain, 4.94 s with the redundant total).
Counts: confirmed 7, rewritten 0, dropped 2.

## Verification run
Combined model (sched of 5 fixed tasks with precedence `leq(iv0.end, iv1.start)`, ordering `leq(s0, s4)`, `no_overlap`, 0/1 Vars with `enforce_if` and `bool2int` counts, `reify`, `in_table`, `has_value_in`, `Element`, `all_different`, `leq(end, mk)` per task, LP enabled once through `std::sync::Once`), objective mk + table cost + 3 x late tasks:

    docker run --rm --network=none -v /tmp/claude-1000/aries:/w --entrypoint sh dcp-eval/aries_rust:v1 -c 'cd /tmp && rustc --edition 2024 -C opt-level=1 /w/comb.rs -o /tmp/a.out --extern aries_solver=$(ls /opt/rust/deps/libaries_solver-*.rlib) -L dependency=/opt/rust/deps && /tmp/a.out'
    total=19 mk=14 cost=2 mode=4 starts=[4, 12, 0, 7, 9] rush=[1, 0, 1, 0, 0] late=[Some(false), Some(true), Some(false), Some(false), Some(false)]
    pick=1 res=6 g=[0, 1, 2]

Hand check: durations sum to 14 so mk >= 14; modes 3 and 4 give res 5 and 6 (cost 4, 2), best cost 2; with no idle time the last task starts at >= 10, so at least one late task: 14 + 2 + 3 = 19.
Minimal example (extracted from the card): `22 [0, 1, 1]`. API scratch program (every listed form: variables, literals, sums, or/and/implies, reify, enforce_if, bool2int, eq/neq/leq/geq/lt/gt, eq_mul, eq_max, eq_min, all_different on terms, Element, in_table, has_value_in, Interval::new_fixed_duration/new, no_overlap, Cumulative, minimize/maximize/solve/enumerate, callbacks, SearchLimit::duration_secs, eval) compiled and ran with and without LP.

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `22 [0, 1, 1]`.
