# MiniZinc — MiniZinc, solver-independent constraint modelling language (here with Gecode)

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
- **Decision variables:** `var 0..9: x;`; `var bool: b;`; `array[1..n] of var 0..9: xs;`; `array[1..n, 1..m] of var 0..3: g;` (`g[i, j]`, `row(g, i)`, `col(g, j)`, 1-based); parameters: `int: n;`, `array[int] of int: a;`; comprehensions: `[e | i in 1..n where c]`
- **Logic constraints:** `/\`, `\/`, `not`, `->`, `<->` (`b <-> x > 3` reifies); `forall(i in 1..n)(e)`; `exists(i in 1..n)(e)`; `bool2int(b)`; `if c then e1 else e2 endif`
- **Arithmetic constraints:** `=`, `!=`, `<`, `<=`, `>`, `>=`; `sum(i in 1..n)(e)`; `*`; `div`; `mod`; `abs(e)`; `max(xs)`; `min(xs)`
- **Other constraints:** (need `include "globals.mzn";`)
  - counting: `all_different(xs)`; `count(xs, v) = c`; `global_cardinality(xs, vals, cnts)`; `nvalue(xs)`
  - indexing/extensional: `a[idx]` with a variable `idx` (element); `table(xs, [| 1, 2 | 2, 1 |])`; `regular(xs, Q, S, d, q0, F)` (`xs` in `1..S`, `d[q, s]` next state, 0 fails, `F` a set)
  - ordering: `increasing(xs)`; `lex_lesseq(xs, ys)`
  - graph: `circuit(succ)`
  - scheduling: `cumulative(s, d, r, b)`; `disjunctive(s, d)`
- **Objectives and solving:** `solve minimize e;` / `solve maximize e;` / `solve satisfy;`; `output [show(x), "\n"];` (each value as its own list element); `show(x)`

## Efficient modelling
First write a correct model. Then make it fast for Gecode:
- **Native globals:** `all_different`, `circuit`, `table`, `regular`, `global_cardinality`, `cumulative` map to native Gecode constraints; avoid pairwise `!=`.
- **Disjunctive:** `disjunctive(s, d)` is native unary scheduling only when `d` is fixed data; with `var` durations it becomes pairwise `\/` constraints.
- **Linear:** `sum(i in 1..n)(w[i] * x[i])` with data weights becomes one `int_lin_eq`; `var * var`, `div`, `mod`, `abs` become `int_times`/`int_div`/`int_mod`/`int_abs` with new variables.
- **Tight domains:** data bounds in `var lo..hi`; `succ[i] in {j | j in 1..n where ok[i, j]}`.
- **Symmetry:** interchangeable items `increasing(xs)`, `lex_lesseq(row_a, row_b)`, `value_precede_chain`.
- **Implied:** redundant totals `sum(bs) = k`.
- **Search:** `solve :: seq_search([int_search(xs, first_fail, indomain_min), int_search(ys, dom_w_deg, indomain_split)]) minimize cost;`.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results.

Docs: https://docs.minizinc.dev/
