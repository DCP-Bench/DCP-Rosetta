# Yices (Python, yices) — Python, SMT solver over integers, Booleans and reals with a term-handle API; satisfaction only, no optimiser

## Minimal working example (SEND+MORE=MONEY)
```python
from yices import Context, Model, Status, Terms, Types
n = Terms.integer
names = "S E N D M O R Y".split()
v = {c: Terms.new_uninterpreted_term(Types.int_type(), c) for c in names}
ctx = Context()
for t in v.values():
    ctx.assert_formula(Terms.arith_geq_atom(t, n(0)))
    ctx.assert_formula(Terms.arith_leq_atom(t, n(9)))
ctx.assert_formula(Terms.distinct(list(v.values())))
ctx.assert_formula(Terms.arith_neq_atom(v["S"], n(0)))
ctx.assert_formula(Terms.arith_neq_atom(v["M"], n(0)))
word = lambda w: Terms.sum([Terms.mul(n(10 ** (len(w) - 1 - i)), v[c]) for i, c in enumerate(w)])
ctx.assert_formula(Terms.arith_eq_atom(Terms.add(word("SEND"), word("MORE")), word("MONEY")))
if ctx.check_context() == Status.SAT:
    model = Model.from_context(ctx, 1)
    print([model.get_value(v[c]) for c in names])
```

## API
Every term is a plain Python `int` handle: Python operators do not build terms (`x + 1` adds to the handle, `x > 3` is a `bool`); build everything with `Terms.*` and wrap numbers with `Terms.integer`.
- **Decision variables:** `Terms.new_uninterpreted_term(Types.int_type(), "x")` (unique names; `Types.bool_type()`, `Types.real_type()`); constants `Terms.integer(5)` (int64, wraps beyond), `Terms.true()`, `Terms.false()`
- **Logic constraints:** `Terms.yand([a, b])`, `Terms.yor([a, b])` (one list; empty `yand` is true, empty `yor` false); `Terms.ynot(a)`; `Terms.implies(a, b)`; `Terms.iff(a, b)`; `Terms.ite(cond, t, e)`; `Terms.eq(a, b)`, `Terms.neq(a, b)` (any sort)
- **Arithmetic constraints:** `Terms.arith_leq_atom(a, b)`, `arith_geq_atom`, `arith_lt_atom`, `arith_gt_atom`, `arith_eq_atom`, `arith_neq_atom`; `Terms.sum([..])`; `Terms.add(a, b)`, `Terms.sub(a, b)`, `Terms.mul(a, b)` (two terms each); `Terms.neg(a)`; `Terms.abs(a)`; `Terms.idiv(a, b)` (floors: -7 div 2 = -4), `Terms.imod(a, b)`; a Boolean as 0/1: `Terms.ite(b, n(1), n(0))`
- **Other constraints:**
  - counting: `Terms.distinct([..])` (the only global; one term gives true, an empty list raises); count: `Terms.sum([Terms.ite(Terms.arith_eq_atom(x, n(k)), n(1), n(0)) for x in xs])`
  - indexing/extensional: element as an `ite` chain over a bounded index; table as `Terms.yor` of `Terms.yand` rows
- **Solving:** `ctx = Context()`; `ctx.assert_formula(t)`, `ctx.assert_formulas([..])`; a product of two variables needs `cfg = Config(); cfg.default_config_for_logic("QF_NIA"); ctx = Context(cfg)`; `ctx.check_context(timeout=s)` → `Status.SAT`, `Status.UNSAT`, `Status.UNKNOWN`, `Status.INTERRUPTED` (ints); `model = Model.from_context(ctx, 1)` only after `SAT` (after `UNSAT` it silently gives zeros); `model.get_value(t)` (`int`, `bool`; `Fraction` for a fractional real); next solution: assert `Terms.yor` of `arith_neq_atom` over the outputs' values (`assert_blocking_clause` misses integer solutions); after `INTERRUPTED` use `ctx.reset_context()` or a new `Context`

## Efficient modelling
Once the model is correct, these often help Yices (SMT):
- **Bounds:** `Terms.arith_geq_atom(x, n(lo))`, `Terms.arith_leq_atom(x, n(hi))` from the data give each integer a finite range.
- **All-different:** `Terms.distinct(xs)` states it in one term, an alternative to pairwise `arith_neq_atom`.
- **Linear arithmetic:** `Terms.sum` with constant `Terms.mul` stays in the default linear context; a product of two variables needs `QF_NIA`, and a case split on a bounded factor keeps it linear: `Terms.sum([Terms.ite(Terms.arith_eq_atom(a, n(k)), Terms.mul(n(k), b), n(0)) for k in range(lo, hi + 1)])`.
- **Booleans for choices:** `Types.bool_type()` terms counted with `Terms.ite(b, n(1), n(0))`.
- **Symmetry:** for interchangeable objects `Terms.arith_leq_atom(x[i], x[i + 1])`.
- **Implied constraints:** redundant totals such as `Terms.arith_eq_atom(Terms.sum(xs), n(total))`.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://yices.csl.sri.com/doc/
