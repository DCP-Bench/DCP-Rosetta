# Sources for `didp`

Existing skills: none found (GitHub code search for `SKILL.md` mentioning didppy, and the
solver's repository: no `skills/`, `.agents/skills/` or `.claude/skills/` folder).

## Shared

- https://didppy.readthedocs.io/en/stable/tutorial.html: DyPDL concepts (object types, element/set/int variables, tables, transitions, base cases, dual bounds, resource variables).
- https://didppy.readthedocs.io/en/stable/solver-selection.html: CABS as the default, CAASDy/ACPS/APPS/LNBS trade-offs, `keep_all_layers`, the restriction on cost expressions.
- https://didppy.readthedocs.io/en/stable/advanced-tutorials/general-cost.html: `dp.max` costs with `FOperator.Max` (MOSP).
- https://didppy.readthedocs.io/en/stable/advanced-tutorials/forced-transitions.html: forced transitions.
- https://didppy.readthedocs.io/en/stable/advanced-tutorials/transition-dominance.html: `add_transition_dominance`.
- https://didppy.readthedocs.io/en/stable/advanced-tutorials/higher-order-expression.html: local variables with `filter`, `sum`, `any`, `all` over sets.
- https://didppy.readthedocs.io/en/stable/debugging.html: common mistakes (Python `and`/`or`, `if` on a condition, built-in `max`, nested-list table indexing, wrong solver), `validate_solution`.
- https://github.com/domain-independent-dp/didp-rs (MIT OR Apache-2.0): source, examples.

## Python

Tested with didppy 0.11.1, Python 3.12.11, Debian bookworm (linux/amd64).

- Installed docstrings (`help(didppy.Model)`, `didppy.CABS`, `didppy.Solution`, `didppy.Transition`, `didppy.Labeling`, `didppy.fractional_knapsack`, `didppy.minimum_spanning_tree`, `SetVar.sum`): exact signatures and parameter names.

Verified by running:
- every example under `assets/python/` and the Quick start (prints `22 ['skip', 'pack', 'pack']`);
- set operators `|`, `&`, `-`, `t.min(s)`, `t[s]`, `t[e, s]`, dict tables with `default`, element tables, float variables;
- several dual bounds: the tightest applies (`eval_dual_bound` gives 4 for bounds `x=4` and `2` in a minimisation, 2 in a maximisation);
- `t[e][j]` raises `TypeError: 'ElementVar' object is not an instance of 'tuple'`; an integer variable as table index raises `failed to extract enum ArgumentUnion`; `bool(cond)`, Python `and` and built-in `max` raise `DIDPPyException: Condition cannot be converted to bool`;
- `IntVar + ElementVar` raises `TypeError`; `elem_var == int_var` returns the Python value `False`; an int table indexed by the element variable bridges them;
- element `e - 3` with `e = 1` evaluates to 18446744073709551614;
- an integer cost of 2·2·10⁹ is reported as -294967296 and optimal (32-bit wrap-around); `add_int_var(target=2**40)` raises `OverflowError`;
- a set element beyond the object type raises `pyo3_runtime.PanicException` during search, which `except Exception` does not catch;
- `validate_solution` returns the recomputed cost and raises `didppy.ValidationError` ("The final state ... does not satisfy any base case");
- `CABS`, `CBFS`, `DFBB`, `ACPS`, `APPS`, `DBDFS`, `CAASDy`, `BreadthFirstSearch`, `ForwardRecursion`, `DDLNS`, `Labeling` solve the same maximisation to the same optimum; `LNBS` requires `time_limit`;
- `search_next()` returns improving solutions with `is_optimal` false until the last, `terminated` true;
- a model without applicable transitions gives `cost None`, `is_infeasible True`.
