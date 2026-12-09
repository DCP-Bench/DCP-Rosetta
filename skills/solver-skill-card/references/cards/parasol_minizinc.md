# Parasol-e (MiniZinc) — MiniZinc, portfolio of CP, LCG and MIP solvers (CP-SAT, Choco, Pumpkin, Picat, Yuck, Dexter, Gurobi)

## Minimal working example (knapsack)
```minizinc
array[1..3] of int: values = [6, 10, 12];
array[1..3] of int: weights = [1, 2, 3];
int: capacity = 5;
array[1..3] of var bool: x;
constraint sum(i in 1..3)(weights[i] * x[i]) <= capacity;
var int: total = sum(i in 1..3)(values[i] * x[i]);
solve maximize total;
output [show(total), " ", show(x), "\n"];
```

## API
- **Decision variables:** `var 0..9: x;`; `var bool: b;`; `array[1..n] of var 0..9: xs;`; `array[1..n, 1..m] of var 0..3: g;` (`g[i, j]`, `row(g, i)`, `col(g, j)`, 1-based); parameters: `int: n;`, `array[int] of int: a;`; comprehensions: `[e | i in 1..n where c]`; integers only (no `var float`)
- **Logic constraints:** `/\`, `\/`, `not`, `->`, `<->` (`b <-> x > 3` reifies); `forall(i in 1..n)(e)`; `exists(i in 1..n)(e)`; `bool2int(b)`; `if c then e1 else e2 endif`
- **Arithmetic constraints:** `=`, `!=`, `<`, `<=`, `>`, `>=`; `sum(i in 1..n)(e)`; `*`; `div`; `mod`; `abs(e)`; `max(xs)`; `min(xs)`
- **Other constraints:** (need `include "globals.mzn";`)
  - counting: `all_different(xs)`; `count(xs, v) = c`; `global_cardinality(xs, vals, cnts)`; `nvalue(xs)`
  - indexing/extensional: `a[idx]` with a variable `idx` (element); `table(xs, [| 1, 2 | 2, 1 |])`; `regular(xs, Q, S, d, q0, F)` (`xs` in `1..S`, `d[q, s]` next state, 0 fails, `F` a set)
  - ordering: `increasing(xs)`; `lex_lesseq(xs, ys)`
  - graph: `circuit(succ)`
  - scheduling: `cumulative(s, d, r, b)`; `disjunctive(s, d)`
- **Objectives and solving:** `solve minimize e;` / `solve maximize e;` / `solve satisfy;`; `minizinc --solver org.psp.parasol -p 8 model.mzn [data.dzn]` (`-p` cores; run from the directory holding `static-schedules/`; `-t` and `-a` are ignored, `-n` is rejected); Parasol never runs `output`: it prints each variable without a defining expression as DZN (`x = [false, true, true];`), then `_objective = 22;` for an optimisation and `----------`; `==========` once the optimum is proven, `=====UNSATISFIABLE=====`; satisfaction stops at its first solution; `var int: t = e;` is not printed (use `var 0..99: t; constraint t = e;` or `var 0..9: v :: add_to_output;`); arrays of two dimensions print as `[| 1, 2 | 3, 4 |]`; `show(x)`

## Efficient modelling
Once the model is correct, these often help Parasol-e (each member flattens the model with its own library):
- **Globals:** `all_different(xs)`, `table(xs, tuples)`, `cumulative(s, d, r, b)` stay one global constraint in CP-SAT, Choco, Pumpkin, Picat and Yuck; Dexter and Gurobi get decompositions; Pumpkin also has `disjunctive(s, d)` but decomposes most other globals.
- **Linear:** `sum(i in 1..n)(w[i] * x[i])` with data `w` becomes one `int_lin_le`/`int_lin_eq` in every member.
- **Tight domains:** data bounds `var lo..hi`; an unbounded `var int` in `!=` or `<->` with a variable fails flattening in the Gurobi member (big-M needs a finite bound).
- **Integers:** `var float` gives no answer (CP-SAT aborts).
- **Symmetry:** for interchangeable items `increasing(xs)`, `lex_lesseq(a, b)` (`lex_lesseq` is global in CP-SAT, Choco, Picat, Yuck).
- **Implied:** redundant totals `sum(bs) = k`.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://github.com/Portfolio-Solver-Platform/parasol
