# Yices (C, libyices) — C, SMT solver over integers, Booleans and reals with term handles; satisfaction only, no optimiser

## Minimal working example (SEND+MORE=MONEY)
```c
#include <stdio.h>
#include <yices.h>
int main(void) {
  yices_init();
  term_t v[8];
  for (int i = 0; i < 8; i++) v[i] = yices_new_uninterpreted_term(yices_int_type());
  context_t *ctx = yices_new_context(NULL);
  for (int i = 0; i < 8; i++) {
    yices_assert_formula(ctx, yices_arith_geq0_atom(v[i]));
    yices_assert_formula(ctx, yices_arith_leq_atom(v[i], yices_int32(9)));
  }
  yices_assert_formula(ctx, yices_distinct(8, v));
  yices_assert_formula(ctx, yices_arith_neq0_atom(v[0]));
  yices_assert_formula(ctx, yices_arith_neq0_atom(v[4]));
  int32_t send[] = {1000, 100, 10, 1, 1000, 100, 10, 1}, money[] = {10000, 1000, 100, 10, 1};
  term_t lhs[] = {v[0], v[1], v[2], v[3], v[4], v[5], v[6], v[1]}, rhs[] = {v[4], v[5], v[2], v[1], v[7]};
  yices_assert_formula(ctx, yices_arith_eq_atom(yices_poly_int32(8, send, lhs), yices_poly_int32(5, money, rhs)));
  if (yices_check_context(ctx, NULL) == YICES_STATUS_SAT) {
    model_t *mdl = yices_get_model(ctx, 1);
    int32_t x[8];
    for (int i = 0; i < 8; i++) yices_get_int32_value(mdl, v[i], &x[i]);
    printf("[%d, %d, %d, %d, %d, %d, %d, %d]\n", x[0], x[1], x[2], x[3], x[4], x[5], x[6], x[7]);
    yices_free_model(mdl);
  }
  yices_free_context(ctx);
  yices_exit();
}
```

## API
`yices_init()` first (a segfault otherwise), `yices_exit()` last; link `-lyices`. Every builder returns a `term_t`, `NULL_TERM` (-1) on failure, and a -1 passed on cascades: check results, `yices_print_error(stderr)`.
- **Decision variables:** `yices_new_uninterpreted_term(yices_int_type())` (`yices_bool_type()`, `yices_real_type()`; not `yices_new_variable`, a quantifier binder); constants `yices_int32(k)`, `yices_int64(k)`, `yices_true()`, `yices_false()`
- **Logic constraints:** `yices_and(n, arr)`, `yices_or(n, arr)`, `yices_and2(a, b)`, `yices_or2(a, b)`, `yices_not(a)`, `yices_implies(a, b)`, `yices_iff(a, b)`, `yices_xor2(a, b)`; `yices_ite(c, t, e)`; `yices_eq(a, b)`, `yices_neq(a, b)` (same type on both sides)
- **Arithmetic constraints:** `yices_arith_leq_atom(a, b)`, `_geq_`, `_lt_`, `_gt_`, `_eq_`, `_neq_`, and `yices_arith_geq0_atom(a)` etc. against 0; `yices_add(a, b)`, `yices_sub`, `yices_mul`, `yices_sum(n, arr)`, `yices_poly_int32(n, coeffs, terms)` (Σ cᵢ·tᵢ); `yices_idiv(a, b)` (floors: -7 div 2 = -4), `yices_imod`, `yices_abs`; a Boolean as 0/1: `yices_ite(b, yices_int32(1), yices_int32(0))`
- **Other constraints:**
  - counting: `yices_distinct(n, arr)` (the only global; n = 0 is an error); count: `yices_sum` of `yices_ite`
  - indexing/extensional: element as a `yices_ite` chain over a bounded index; table as `yices_or` of `yices_and` rows
- **Solving:** `context_t *ctx = yices_new_context(NULL)`; a product of two variables needs `ctx_config_t *cfg = yices_new_config(); yices_default_config_for_logic(cfg, "QF_NIA"); ctx = yices_new_context(cfg);`; `yices_assert_formula(ctx, t)`; `yices_check_context(ctx, NULL)` → `YICES_STATUS_SAT`, `_UNSAT`, `_UNKNOWN`, `_INTERRUPTED`; `model_t *mdl = yices_get_model(ctx, 1)` only after SAT (NULL otherwise); `yices_get_int32_value(mdl, t, &x)`, `yices_get_int64_value`, `yices_get_bool_value` (return -1 on failure); next solution: assert `yices_or` of `yices_arith_neq_atom` over the outputs' values (`yices_assert_blocking_clause` misses integer solutions); free each model, context and config

## Efficient modelling
Once the model is correct, these often help Yices (SMT):
- **Bounds:** `yices_arith_geq_atom(x, yices_int32(lo))`, `yices_arith_leq_atom(x, yices_int32(hi))` from the data give each integer a finite range.
- **All-different:** `yices_distinct(n, xs)` states it in one term, an alternative to pairwise `yices_arith_neq_atom`.
- **Linear arithmetic:** `yices_poly_int32` (constant coefficients) stays in the default linear context; a product of two variables needs `QF_NIA`, and a case split on a bounded factor (`yices_ite(yices_arith_eq_atom(a, yices_int32(k)), yices_mul(yices_int32(k), b), yices_zero())` per `k`, summed) keeps it linear.
- **Booleans for choices:** `yices_bool_type()` terms counted with `yices_ite(b, yices_int32(1), yices_int32(0))`.
- **Symmetry:** for interchangeable objects `yices_arith_leq_atom(x[i], x[i + 1])`.
- **Implied constraints:** redundant totals such as `yices_arith_eq_atom(yices_sum(n, xs), yices_int32(total))`.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://yices.csl.sri.com/doc/
