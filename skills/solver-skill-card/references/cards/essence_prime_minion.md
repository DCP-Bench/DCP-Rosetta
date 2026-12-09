# Essence' (Savile Row, Minion) — Essence', declarative constraint modelling language translated to the Minion CP solver

## Minimal working example (knapsack)
```essence'
language ESSENCE' 1.0
letting values = [6, 10, 12]
letting weights = [1, 2, 3]
letting capacity = 5
find x : matrix indexed by [int(1..3)] of bool
find total : int(0..28)
maximising total
such that
    (sum i : int(1..3) . weights[i] * toInt(x[i])) <= capacity,
    total = sum i : int(1..3) . values[i] * toInt(x[i])
```

## API
- **Decision variables:** `find a, b : int(0..9)`; `find p : bool`; `find xs : matrix indexed by [int(1..n)] of int(0..9)`; `find g : matrix indexed by [int(1..n), int(1..m)] of bool` (`g[i,j]`, row slice `g[i,..]`, `flatten(g)`); every `find` needs a finite domain (plain `int` is an error)
- **Constants:** `letting n = 4`; `letting d = [3, 1, 4]`; `letting t = [[1, 2], [2, 3]]`; `letting ev = [ i | i : int(1..8), i % 2 = 0 ]`; `$` starts a comment
- **Logic constraints:** `/\`, `\/`, `!`, `->`, `<->`; `forAll i, j : int(1..n) . e`; `exists i : int(1..n) . e`; `and([e1, e2])`; `or([e1, e2])`; `toInt(b)` (bool to 0/1)
- **Arithmetic constraints:** `=`, `!=`, `<`, `<=`, `>`, `>=`; `sum i : int(1..n) . e`; `sum(xs)`; `*`; `/` (floor); `%`; `**`; `|e|`; `max(xs)`; `min(xs)`; `max(a, b)`; `min(a, b)`
- **Other constraints:**
  - counting: `allDiff(xs)`; `gcc(xs, vals, counts)` (exact counts); `atleast(xs, vals, counts)`; `atmost(xs, vals, counts)`
  - indexing/extensional: `d[idx]` with a variable `idx`, `d[x[1]]` (element); `table([x1, x2], t)` (rows of `t` are the allowed tuples)
  - ordering: `xs <=lex ys`; `xs <lex ys`
- **Objectives and solving:** `minimising e` / `maximising e` (one line before `such that`; none for satisfaction); `branching on [xs, y]`; `heuristic sdf` (also `conflict`); the constraints follow `such that`, comma-separated, no trailing comma

## Efficient modelling
Once the model is correct, these often help Savile Row + Minion:
- **Globals:** `allDiff(xs)` becomes one `gacalldiff`, `table([x, y], tuples)` one `table`, where pairwise `!=` gives one constraint per pair; `gcc(xs, vals, counts)` for fixed counts.
- **Linear sums:** `sum i : int(1..n) . w[i] * toInt(b[i])` becomes one `weightedsumleq`/`geq`; `*`, `/`, `%` of two variables become `product`/`div`/`modulo` constraints.
- **Tight domains:** `find x : int(lo..hi)` with tight bounds, also for `total`; they become Minion's domains.
- **Lookups:** `cost[i, s[i]]` with `s` declared within the matrix range becomes `watchelement`.
- **Symmetry:** `p[1] = 1` on a cyclic tour; `g[i,..] <=lex g[i+1,..]` for identical rows; `c[i] <= c[i+1]` for interchangeable entries.
- **Implied constraints:** `(sum i : int(1..n) . cap[i]) >= (sum i : int(1..n) . dem[i])`, parenthesised.
- **Search:** `branching on [p, s]`, `heuristic sdf`, before `minimising`.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://savilerow.cs.st-andrews.ac.uk/documentation/
