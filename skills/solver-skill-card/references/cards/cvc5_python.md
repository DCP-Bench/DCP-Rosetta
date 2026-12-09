# cvc5 (Python, pythonic) — Python, SMT solver with a Z3-style API (integers, Booleans, arrays, bit-vectors); satisfaction only, no optimiser

## Minimal working example (SEND+MORE=MONEY)
```python
import cvc5.pythonic as c5
S, E, N, D, M, O, R, Y = c5.Ints("S E N D M O R Y")
letters = [S, E, N, D, M, O, R, Y]
solver = c5.Solver()
for v in letters:
    solver.add(v >= 0, v <= 9)
solver.add(c5.Distinct(*letters), S != 0, M != 0)
solver.add(1000 * S + 100 * E + 10 * N + D + 1000 * M + 100 * O + 10 * R + E
           == 10000 * M + 1000 * O + 100 * N + 10 * E + Y)
if solver.check() == c5.sat:
    m = solver.model()
    print([m.eval(v).as_long() for v in letters])
```

## API
- **Decision variables:** `c5.Int(name)`; `c5.Ints("a b c")`; `c5.IntVector(name, n)`; `c5.Bool(name)`; `c5.Bools("p q")`; `c5.BoolVector(name, n)`; `c5.Real(name)`; `c5.BitVec(name, width)`; names must be unique per variable; no domains, bound them with constraints; nested lists: `[[c5.Int(f"g{i}_{j}") for j in range(m)] for i in range(n)]`
- **Logic constraints:** `c5.And(a, b)` / `c5.And(list)`; `c5.Or(...)`; `c5.Not(a)`; `c5.Implies(a, b)`; `c5.Xor(a, b)`; `a == b` on Booleans (⇔); `c5.If(cond, t, e)`; `c5.BoolVal(True)`; `c5.IntVal(3)`; Python `and`/`or`/`not` and chained `0 <= x <= 3` raise an error; `c5.Or([])` and `c5.And([])` crash (guard empty lists)
- **Arithmetic constraints:** `==`, `!=`, `<`, `<=`, `>`, `>=`; `+`, `-`, `*`, `**` (int exponent); `x / k` (integer floor division on Int, no `//`); `x % k` (≥ 0); `c5.Sum(xs)` (`c5.Sum([])` is 0); `c5.Product(xs)`; max/abs via `c5.If(a > b, a, b)`; Boolean as number: `c5.If(b, 1, 0)` (Bool + Bool is not allowed)
- **Other constraints:**
  - counting: `c5.Distinct(xs)` or `c5.Distinct(a, b, c)`; count: `c5.Sum([c5.If(x == v, 1, 0) for x in xs])`
  - indexing/extensional: array `t = c5.Array("t", c5.IntSort(), c5.IntSort())`, `c5.Select(t, i)` or `t[i]` (variable index), fix entries with `solver.add(t[k] == val)`; uninterpreted `f = c5.Function("f", c5.IntSort(), c5.IntSort())`, `f(x)`; table: `c5.Or([c5.And(a == p, b == q) for p, q in rows])`
  - bit-vectors: `c5.ULE(a, b)`, `c5.ZeroExt(k, a)` (widen by k bits), `c5.BitVecVal(v, width)`
- **Solving:** `solver = c5.Solver()` (or `c5.SolverFor("QF_LIA")` to fix the logic); `solver.add(c1, c2, ...)` or `solver.add(list)`; `solver.check()` is `c5.sat` / `c5.unsat` / `c5.unknown`; `m = solver.model()`; `m.eval(e, model_completion=True)` (needed for variables the model leaves free); `.as_long()` int, `c5.is_true(m.eval(b))` Boolean; `solver.push()` / `solver.pop()`; to maximise, re-add `obj > best` after each sat answer (see example)

## Efficient modelling
Once the model is correct, these often help cvc5 (SMT):
- **Bounds:** `x >= lo, x <= hi` from the data give each `Int` a finite range. Few values: `c5.Or([x == v for v in vals])`.
- **All-different:** `c5.Distinct(xs)` over bounded `Int`s states it in one term, an alternative to a one-hot `Bool` grid with `c5.Sum(c5.If(...))`.
- **Linear arithmetic:** `+`, `-`, constant `*`, `c5.Sum` stay linear; a product of variables is nonlinear, and a case split on a bounded `a` keeps it linear: `c5.Sum([c5.If(a == v, v * b, 0) for v in range(lo, hi + 1)])`.
- **Lookups:** constant table as `t = c5.Array("t", c5.IntSort(), c5.IntSort())`, `solver.add(t[k] == row[k])`, bounded index, `t[i]`, an alternative to an `Or` of `And` rows; arrays need `c5.Solver()` (`QF_LIA` rejects them).
- **Symmetry:** for interchangeable objects `x[i] <= x[i + 1]` prunes permuted solutions.
- **Implied constraints:** redundant totals such as `c5.Sum(xs) == total`.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://cvc5.github.io/docs/latest/api/python/pythonic/pythonic.html
