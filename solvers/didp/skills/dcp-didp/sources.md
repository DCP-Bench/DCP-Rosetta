# Sources for `didp`

Existing skills: none found (GitHub code search for `SKILL.md` mentioning didppy; the skills.sh
registry, `npx skills find didp` / `didppy` / `dynamic programming`; the solver's repository: no
`skills/`, `.agents/skills/` or `.claude/skills/` folder).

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
- a model without applicable transitions gives `cost None`, `is_infeasible True`;
- a satisfaction model (default costs, no dual bound) reports its first solution with `cost 0`, `is_optimal True`;
- `dp.minimum_spanning_tree(unvisited.add(loc).add(0), dist)` as a second TSP dual bound: 18 random cities proven in 0.03 s instead of 1.86 s, 30 cities in 7.6 s (the 30-city case does not finish in 25 s without it);
- `dp.fractional_knapsack` returns a `FloatExpr`; `add_dual_bound` of it in an integer model raises `RuntimeError ... continuous cost expression`; `math.ceil`/`math.floor`/`round` of it give an `IntExpr` that is accepted;
- `%` and `//` truncate towards zero (`-7 % 3` gives -1, `-7 // 2` gives -3); an integer state expression `2**31 - 1 + 1` evaluates to -2147483648;
- set operations take element expressions (`s.contains(e + 1)`, `s.add(e * 2)`);
- preconditions are evaluated in list order with short-circuit: `[i < 2, t[i] > 0]` is safe at `i == 2`, `[t[i] > 0, i < 2]` panics; a lookup in the cost or an effect guarded by a precondition is safe, unguarded it panics;
- `dp.fractional_knapsack` accepts int lists, int tables and an int resource variable as capacity (24.0 on the docstring data);
- a target state violating a state constraint makes CABS report `is_infeasible`;
- a maximisation with base-case costs 10 and 0: a dual bound including the base cost (11) gives the optimum 11; one leaving it out (3) gives 3, reported optimal;
- `assets/python/all-solutions` and `assets/python/flow-shop` checked against brute force (3 subsets, 2 with fewest numbers; makespan 22).

Lessons from a modelling campaign on ten benchmark problems (accepted models): a remaining amount that must reach exactly 0 modelled as a resource variable gave no solution (fixed with a plain integer variable); a bin-packing satisfaction model only finished once state constraints pruned states whose remaining weight exceeded the remaining room.
