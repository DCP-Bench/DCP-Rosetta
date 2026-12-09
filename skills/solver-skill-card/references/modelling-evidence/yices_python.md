# Efficient modelling evidence: yices_python

Card written 2026-12-09 from the dcp-yices skill (interfaces/python.md) and verified in the yices_python image (Yices 2.7.0, MCSAT build, yices 1.1.6 binding). Yices has no optimiser in its API and the integration is satisfaction-only, so the example is SEND+MORE=MONEY and there is no objective bullet.

## Runs
- Example: prints `[9, 5, 6, 7, 1, 0, 8, 2]`.
- Every API form in one scratch program, solved SAT and checked against the values read back: comparisons, sum/add/sub/mul/neg/abs, `distinct` over three bounded integers, a count as a sum of `ite`, an element as an `ite` chain over a bounded index, a table as an or of and-rows, Boolean reification with `iff`, a real term. Floor semantics: `idiv(-7, 2) = -4`, `imod(-7, 3) = 2`. A product of two variables solved SAT in a `QF_NIA` context. Empty `yand`/`yor` are true/false. `get_value` on a real with an integral value returns `int`. `reset_context()` works after a check.
- No-good enumeration over the outputs: two integers in 0..2, all different, gives 6 solutions.
- Linear case split of a product (Python run): `p = Σ_k ite(a == k, k·b, 0)` for a in 0..4, b in -3..3, enumerated: 35 pairs, `p == a·b` on every one.

## Claims check
- Bounds, all-different, Booleans for choices, symmetry, implied totals: describe constructs only, no claim about engine internals.
- "Constant coefficients stay in the default linear context; a product of two variables needs QF_NIA": confirmed by run and by the skill's recorded error (`the context does not support non-linear arithmetic` in a default context).
- No speed claims were made.

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `[9, 5, 6, 7, 1, 0, 8, 2]`.
