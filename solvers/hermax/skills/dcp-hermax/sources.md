# Sources for `hermax`

## Shared

Documentation and package: see the links below; tested versions are under Python.

## Python

Tested with hermax 1.3.8 (with python-sat 1.9.dev27), Python 3.12.11, Linux, inside the
`python:3.12.11-slim-bookworm` image with `pip install hermax==1.3.8`. The earlier rounds
below keep the version they were run on: 1.2.9, 1.3.0 and 1.3.6; the 1.3.8 round lists what
changed since 1.3.6.

Documentation:

- <https://hermax.readthedocs.io/en/latest/> — documentation index: quick start, modelling,
  portfolio, incremental solvers, API reference, examples
- <https://github.com/josalhor/hermax> — repository and README (modelling example,
  `m.obj` soft-clause usage, `solve`, `result.status`/`result.cost`)
- <https://pypi.org/project/hermax/> — package metadata (Apache-2.0)
- <https://hermax.readthedocs.io/en/latest/acknowledgments.html> — backend solver credits

Search statistics (hermax 1.3.0): none. `SolveResult` holds only `assignment`, `backend`, `cost`, `ok`, `proven`, `raw_model`, `status`, `tier_costs` and `tier_models`; the default CoreTrail backend (`hermax.core.coretrail_native.CoreTrail`) offers clause, soft-clause, solve, status, cost, model and stop methods, but no counters of conflicts, SAT calls or cores, and `set_callback` is only a termination callback.

Verified on hermax 1.3.8 (what changed since 1.3.6):

- New: `m.trunc_div(x, k)` and `m.trunc_mod(x, k)` (toward zero: -7 by 4 gives -1 and -3,
  where `floor_div` gives -2); `m.count(literals)` returns a reusable count with
  `.threshold(k)` (a literal for "at least k"), `.extend`, `.merge` and `.size`;
  `m.compile()` and `m.prepare()` build without searching.
- `m.max` and `m.min` take `IntVar`s, Boolean literals, constants and `m.product`,
  `%` results; a linear expression such as `s + d` still raises `TypeError` (as does
  `m.sum_var([a + 1, b])`), so give it an `IntVar` with an equality first.
- Unchanged and still unsupported: `vec[k] + 2` on an element selected by an `IntVar`,
  `lit | (x == y)`, and `sum` over `x == y` relations between two variables. A one-column
  `table` over a million-value domain still runs out of memory under 2 GB.
- A tour-building model that took over 60 s per instance on 1.3.5 and 1.3.6 solves all five
  instances in 1.9 s in total on 1.3.8 (0.4 s on 1.3.0 and 1.3.1).

Verified on hermax 1.3.6 (what changed since 1.3.0):

- `m.product(x, y)` for two bounded integers (signed) and `m.product(b, x)` for a Boolean
  times an integer return integers; `x * y` between two decision variables still raises
  `TypeError`. `m.abs(expr)` takes a signed linear expression and works directly in the
  objective (`m.obj += m.abs(x + y)`).
- Wide integer domains are encoded in binary by hermax itself: `N == 7 * q` over ten digit
  variables with `q` in 0..1.43e9 solves in 0.0 s under a 2 GB address-space limit.
  A `table` over a wide domain and the `"time"` backend of `cumulative` over a long horizon
  still need memory in proportion to the rows or ticks.
- `m.no_overlap(starts, durations)` posts no-overlap for one machine (post it with `m &=`);
  `m.cumulative(starts, durations, demands, capacity)` accepts bounded `IntVar`s for
  durations, demands and capacity.
- `m.table` takes Boolean literals with `True`/`False` rows.
- All nine assets (the seven earlier ones and `variable-durations`, `product-abs`) give
  their README's expected output.

Verified on hermax 1.3.0 (inside the image):

- `m.obj[w] += lit` raises `TypeError: obj[w] is no longer supported`; `m.obj += 5 * l`
  leaves `l` false at cost 0, `m.obj += 5 * ~l` sets it true; `m.obj += -x`, `-1 * x` and
  `-sum(...)` maximise (cost reported negated). `add_soft` warns `FutureWarning`
  (deprecated); a reified constraint with `m.obj += w * ~r` is the soft form.
- `Model.solve` defaults: `sat_solver_name="g4"`, `maxsat_backend="coretrail"`.
- `cumulative(...)` returns a constraint ("post it with `model &=`"); called on its own line
  it is dropped (all 30 random unit-demand and 30 general instances overlapped); posted with
  `m &=` the scheduling example gives makespan 8 again (1.2.9: 8 without `m &=`).
- Native linear constraints over IntVars: `189b + 180o + 175g == 15750` (each 0..100) solved
  in 0.01 s (1.2.9 never finished building it); the four-fruit system
  `b + o + m + a == 100`, `189b + 225o + 245m + 945a == 31500` minimising `b + a` in 0.57 s;
  four constraints with coefficients 10..400 over six 0..20 IntVars in 2.2 s.
- Objective through an auxiliary `IntVar` (`tot == cost`, `m.obj += tot`) on a random 12x12
  assignment: 0.16 s, against 0.01 s with `m.obj += cost` (1.2.9: did not finish in 300 s on
  4x4).
- `x % 7` (a `ModExpr`) and `m.modulo(x, 7)` work; `abs(expr)` and `IntVar * IntVar` raise
  `TypeError`; `(x != y).iff(r)` works; `m.vector(list_of_intvars).all_different()` works.
- `x.piecewise(base_value=..., steps={t: v})`: the step value holds from `x >= t` on; with the
  objective minimised it picks the cheapest case. `sum_expr` takes a generator.
- `m.table([a, b, c, d], allowed=rows)` over 18 enumerated rows returns one of them.
- `(s1 + 5 <= s2).only_if(o)` with the converse under `~o`: two tasks never overlap, makespan
  is the sum of durations.
- 3-SAT with 400 random variables at 4.26 clauses per variable is `interrupted` after a 20 s
  limit; with 300 variables it is proven `unsat` in 17 s.
- All seven assets give their README's expected output.

Verified on hermax 1.2.9 (inside the image):

- Soft-clause polarity: `m.obj[w] += literal` pays `w` when the literal is false
  (`minimise` example chooses the cheapest assignment; `maximise` reports the forgone weight).
- `solve(time_limit=...)` returns `interrupted` after the limit (2.03 s against a 2.0 s
  limit on pigeonhole 14 into 13) and `r.backend` names `hermax.PortfolioSolver[...]`.
- `r.cost` is `None` when the model has no soft clauses.
- Blocking-clause enumeration: two free Booleans give 4 answers when auxiliary variables are
  blocked too, 2 when only the reported variable is blocked.
- Incremental re-solve after blocking returns the next-best cost; the all-optimal loop
  matched brute force (10 optimal, one solution).
- `m.scale(x, -1)` raises `ValueError`; `x % 3` raises `TypeError`; `r[sum]` raises
  `TypeError: Unsupported decode target`; `(x | y) | False` raises `TypeError`;
  `m &= m.cumulative(...)` raises `TypeError`; `DivExpr != v` is a `PBConstraint` that `|`
  rejects; `m.floor_div(x, k)` returns an `IntVar` usable in `z == 3*q + 1`.
- `result.ok` is `True` for `sat`, `optimum` and `interrupted_sat`
  (`hermax/model/core.py`, `SolveResult.ok`).
- Scheduling example: `cumulative` plus a makespan `IntVar` as `m.obj += makespan` gives the
  brute-force makespan 8.
- Soft-clause encoding of a random 4x4 assignment (costs up to 125) solved in 0.01 s; the
  encoding with `total == sum(c * x)` as objective did not finish within 300 s.
- A lone `m.int("x", 0, 5333333)` with a trivial constraint did not finish within 100 s under
  a 2 GB limit (not reproduced as a memory kill).

- Round 2 probes (inside the image): `r[matrix]` returns a list of row lists of the matrix
  shape; `m &= (a[0] + a[1] == a[2] + 1)` is feasible; three tasks of durations 3, 2, 4 under
  `cumulative(..., [1, 1, 1], 1)` give makespan 9 (no overlap); `q[0] != q[1]` posts a literal
  usable in a block.
- `interrupted_sat` was not triggered in round 2 probes (time limits 1, 2, 3 and 8 s on
  a 300-item knapsack and a random clause-plus-soft model: `interrupted` with no solution,
  or `optimum`). The status stays in the table because `SolveResult.ok` covers it.

Independent toy test (add-solver toy problems, solved by a tester from this skill only,
in the same image): 18/18 passed after one repair round. First run 13/18: all five
failures were knapsack variants with the minimise sign used for a maximisation (the Common
issues sign row was then added). Per-problem results:

| Problem | Result |
|---|---|
| cryptarithm/ab-ab-aaa | PASS (infeasibility reported) |
| cryptarithm/send-more-money | PASS (feasible solution) |
| cryptarithm/two-two-four | PASS (feasible solution) |
| graph-colouring/cycle6 | PASS (optimal, 2) |
| graph-colouring/k4-tail | PASS (optimal, 4) |
| graph-colouring/petersen | PASS (optimal, 3) |
| jobshop/ft06 | PASS (optimal, 55) |
| jobshop/small | PASS (optimal, 11) |
| knapsack/p01 | PASS (optimal, 309) |
| knapsack/small | PASS (optimal, 15) |
| knapsack-all-optimal/fourteen | PASS (all 9 optimal) |
| knapsack-all-optimal/ties | PASS (all 5 optimal) |
| knapsack-all-optimal/unique | PASS (all 1 optimal) |
| n-queens/n3 | PASS (infeasibility reported) |
| n-queens/n4 | PASS (feasible solution) |
| n-queens/n8 | PASS (feasible solution) |
| n-queens-all/n6 | PASS (all 4 solutions) |
| n-queens-all/n8 | PASS (all 92 solutions) |

Tester total: **18/18 passed** (final run, after one repair round).

The README cross-cutting failures ("only instances with name/note keys fail", "exit code with
no useful message") did not occur in the tester's runs; the tester read only the named keys.

Refactored from an earlier integration skill; examples verified inside the same image.
