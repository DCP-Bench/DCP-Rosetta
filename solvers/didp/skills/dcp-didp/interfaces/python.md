# DIDP in Python (didppy)

`didppy` is the official Python interface to DIDP, a binding over the Rust solvers.
Shared concepts, statuses and enumeration: [SKILL.md](../SKILL.md).

## Install

```bash
pip install didppy
python -c "import didppy; print(didppy.__version__)"
```

Open source (MIT or Apache-2.0), no licence. JSON input: the standard library's `json`.
Details: [quick start](https://didppy.readthedocs.io/en/stable/quickstart.html)

## Quick start

```python
import didppy as dp

values, weights, capacity = [6, 10, 12], [1, 2, 3], 5
n = len(values)
model = dp.Model(maximize=True)
item = model.add_object_type(number=n)
i = model.add_element_var(object_type=item, target=0)       # next item to decide on
room = model.add_int_resource_var(target=capacity, less_is_better=False)  # capacity left
value, weight = model.add_int_table(values), model.add_int_table(weights)
model.add_transition(dp.Transition(name="pack", cost=value[i] + dp.IntExpr.state_cost(),
    preconditions=[i < n, weight[i] <= room], effects=[(i, i + 1), (room, room - weight[i])]))
model.add_transition(dp.Transition(name="skip", cost=dp.IntExpr.state_cost(),
    preconditions=[i < n], effects=[(i, i + 1)]))
model.add_base_case([i == n])
model.add_dual_bound(sum(values))                           # upper bound: maximisation
solution = dp.CABS(model, quiet=True).search()
if solution.is_optimal:
    print(solution.cost, [t.name for t in solution.transitions])  # 22 ['skip', 'pack', 'pack']
```

## Modelling

API reference: [didppy API](https://didppy.readthedocs.io/en/stable/api-reference.html)

| Need | API |
|---|---|
| model | `dp.Model(maximize=False, float_cost=False)` |
| object type `0..n-1` | `obj = model.add_object_type(number=n)` |
| element variable | `model.add_element_var(object_type=obj, target=0)` |
| set variable | `model.add_set_var(object_type=obj, target=[0, 2])` (a list or a set constant) |
| integer / float variable | `model.add_int_var(target=0)`, `model.add_float_var(target=0.0)` |
| resource variable | `model.add_int_resource_var(target=c, less_is_better=False)`; also element, float, set |
| table of constants | `model.add_int_table(list)` (1-3-D nested list, or `dict` with `default=`); `add_bool_table`, `add_float_table`, `add_element_table`, `add_set_table(lists, object_type=obj)` |
| table lookup | `t[e]`, `t[e, j]` (a tuple, never `t[e][j]`); index with element variables/expressions and ints; an index can reach `n` as an end marker only if the table (int, bool, set, ...) has `n + 1` entries, or every lookup is guarded |
| sum / max / min of a table over a set | `t[s]`, `t[e, s]`; `t.max(s)`, `t.min(s)` |
| set constant | `model.create_set_const(object_type=obj, value=[...])` |
| set operations (`j` an int or an element expression, e.g. `row + c`) | `s.add(j)`, `s.remove(j)`, `s.contains(j)`, `s.is_empty()`, `s.len()`, `s.complement()`, `s \| t`, `s & t`, `s - t`, `s.issubset(t)` |
| reduce over a set with an expression | `x = model.add_local_var()`; `s.sum(x, f(x))`, `s.max(x, ..)`, `s.filter(x, cond)`, `s.any(x, cond)`, `s.all(x, cond)` |
| conditions | `==`, `!=`, `<`, `<=`, ... between integer expressions and ints, or element expressions and ints; combine with `&`, `\|`, `~` |
| if-then-else | `cond.if_then_else(a, b)` |
| arithmetic | `+ - * // %`, `abs(e)`, `dp.max(a, b)`, `dp.min(a, b)`; `/` gives a float; plain ints are constants; Python's `sum([...])` of expressions works |
| state function (derived value, cached per state) | `model.add_int_state_fun(expr)`; also bool, element, set, float |
| transition | `dp.Transition(name=str, cost=expr, preconditions=[cond, ...], effects=[(var, expr), ...])`, then `model.add_transition(t)` (returns an id) |
| cost forms | `x + dp.IntExpr.state_cost()`, `dp.max(x, dp.IntExpr.state_cost())`, ...; omitted cost = `state_cost()` (adds 0) |
| forced transition | `model.add_transition(t, forced=True)`: taken first whenever applicable |
| base case | `model.add_base_case([cond, ...], cost=expr)` (cost optional, 0 by default) |
| state constraint | `model.add_state_constr(cond)` (also checked on the target state: violated there, the model is infeasible) |
| dual bound | `model.add_dual_bound(expr)` (repeatable; the tightest applies) |
| transition dominance | `model.add_transition_dominance(id_a, id_b, conditions=[...])` |
| bounds from relaxations | `dp.minimum_spanning_tree(set, cost_table)` (an int expression: routing, `unvisited.add(loc).add(0)`); `dp.fractional_knapsack(set, capacity, values, weights)` (values and weights as int or float lists or 1-D tables, capacity an int, variable or expression) is a float expression: in an integer model bound with `math.ceil(...)` when maximising, `math.floor(...)` when minimising |

Element and integer expressions do not mix: `int_var + elem_var` raises `TypeError`, and
`elem_var == int_var` is plain Python object equality (`False`), not a condition. Bridge
with a table: `model.add_int_table(list(range(n)))[elem_var]`. Integer variables cannot
index tables; use element variables.

**One transition per choice.** Create transitions in a Python loop over the data and put
the parameters in the name, so the solution can be decoded:

```python
for j in range(n):
    model.add_transition(dp.Transition(name=f"visit {j}", cost=dist[loc, j] + dp.IntExpr.state_cost(),
        preconditions=[unvisited.contains(j)], effects=[(unvisited, unvisited.remove(j)), (loc, j)]))
```

**Preconditions are checked in list order** and stop at the first one that fails; the cost
and the effects are evaluated only when every precondition holds. So a lookup is safe after a
guard: `preconditions=[i < n, weight[i] <= room]`, never `[weight[i] <= room, i < n]` (a
`PanicException` when `i == n`).

State variables can be kept in Python lists (one per machine, colour or job) and used in a
loop like any other variable.

A single transition over an element variable (`value[i]`) is enough when the choice does
not depend on a parameter (knapsack: pack or skip item `i`). A state variable cannot be
selected by an expression (no "the free time of machine `m[i]`"): when the variable to
update depends on the choice, make one transition per choice and fix the variable in the
Python loop.

## Solving

```python
solver = dp.CABS(model, f_operator=dp.FOperator.Plus, time_limit=60, quiet=True, threads=1)
solution = solver.search()
```

| Attribute | Meaning |
|---|---|
| `solution.is_optimal` | proven optimal |
| `solution.cost` | the path cost (the objective), `None` if no solution |
| `solution.is_infeasible` | proven no solution |
| `solution.time_out` | the time limit was reached |
| `solution.best_bound` | best dual bound found |
| `solution.transitions` | the transitions in order (`Transition` objects with `.name`) |

- `time_limit` is in seconds.
- `f_operator`: `dp.FOperator.Plus` (default), `.Product`, `.Max`, `.Min`, matching the
  cost form of every transition.
- `keep_all_layers=True` when a state can be reached with different numbers of transitions.
- Anytime use: `solution, terminated = solver.search_next()` in a loop returns each
  improving solution until `terminated`.
- Other solvers take the same model: `dp.CAASDy(model, time_limit=..)`, `dp.ACPS`,
  `dp.APPS`, `dp.LNBS(model, time_limit=..)` (time limit required), `dp.ForwardRecursion`.
- Logs go to stdout unless `quiet=True`.

**Reading values.** Decode the transition sequence (names, or the parameter in the name),
and rebuild derived values (start times, loads) by replaying it in Python or in didppy:

```python
state = model.target_state
for t in solution.transitions:
    state = t.apply(state, model)    # state[var] reads a variable
final = solution.state(model)         # the state after the last transition
model.validate_solution(solution.transitions)  # recomputes and returns the cost; raises dp.ValidationError if infeasible
```

**Re-solving from another start.** The target state can be changed:
`state = model.target_state; state[var] = value; model.target_state = state`, then create a
new solver. A transition cannot be changed once added: to restrict transitions, build a new
model.

### Debugging

Build a state and evaluate the parts of the model on it:

```python
state = model.target_state
state[i] = 2                                  # set any variable
model.is_base(state)                          # does a base case hold?
transition.is_applicable(state, model)        # are its preconditions met?
model.check_state_constr(state)               # do the state constraints hold?
(cost_expr).eval(state, model)                # any expression or condition
model.eval_dual_bound(state)                  # the dual bound there
```

### Errors

Model mistakes raise `TypeError` or `didppy.DIDPPyException` at construction.
An index out of range (a table, an element beyond the object count, a set element) raises
`pyo3_runtime.PanicException` during search, which derives from `BaseException`:
`except Exception` does not catch it.

## All solutions

No built-in enumeration: one solution per search. Partition the search as in
[SKILL.md](../SKILL.md#all-solutions), building one model per part with only the transitions
it allows; [all-solutions](../assets/python/all-solutions/README.md) is a complete program
for all solutions and all optimal solutions.

## Common issues

| Problem | Likely cause | Fix |
|---|---|---|
| `DIDPPyException: Condition cannot be converted to bool` | Python `and`/`or`/`not`, `if cond:`, or built-in `max`/`min` on expressions | `&`, `\|`, `~`, `cond.if_then_else(a, b)`, `dp.max`, `dp.min` |
| `TypeError: 'ElementVar' object is not an instance of 'tuple'` | `table[i][j]` | `table[i, j]` |
| `TypeError: failed to extract enum ArgumentUnion ('Element \| Set')` | table indexed by an integer variable | index with an element variable |
| `TypeError: unsupported operand type(s) for +: 'builtins.IntVar' and 'builtins.ElementVar'` | element and integer mixed | bridge through an int table ([Modelling](#modelling)) |
| `PanicException: insert at index 7 exceeds fixbitset size 4` | set element outside the object type | check the index range; size the object type from the data |
| Element value `18446744073709551614` | `e - k` below 0 wraps (unsigned) | guard with a precondition, or use an integer variable |
| Wrong optimum with `dp.max` costs | `f_operator` left at `Plus` | `dp.CABS(model, f_operator=dp.FOperator.Max)` |
| Negative or wrong cost on big data | 32-bit integer overflow, in costs and integer state variables (`2**31 - 1 + 1` is `-2147483648`) | keep values within ±2·10⁹ |
| A divisibility or parity test fails on negative values | `%` and `//` truncate towards zero: `-7 % 3` is `-1` | test `x % k == 0` (true for negatives too), or keep values non-negative |
| `RuntimeError: ... Could not add a dual bound with a continuous cost expression` | a float bound (e.g. `dp.fractional_knapsack`) in an integer model | `math.ceil(bound)` when maximising, `math.floor(bound)` when minimising |
| `OverflowError: out of range integral type conversion attempted` | an integer variable target beyond 32 bits | same |
| Variable unchanged after a transition | no effect listed for it (effects keep everything else) | add the effect |
| Search slow | dual bound missing or `0` | add a bound: cheapest remaining costs, `table[set]`, `t.min(s)` |
| A transition never used | not added with `model.add_transition` | add it |

## Runnable examples

- [knapsack](../assets/python/knapsack/README.md): maximise, JSON input, resource variable, upper dual bound
- [tsp](../assets/python/tsp/README.md): minimise, set variable, transition per city, lower dual bound
- [weighted-tardiness](../assets/python/weighted-tardiness/README.md): scheduling, state function, start times from the order
- [bottleneck-sequencing](../assets/python/bottleneck-sequencing/README.md): minimise a maximum with `FOperator.Max`
- [subset-sum](../assets/python/subset-sum/README.md): satisfaction (no cost)
- [infeasible](../assets/python/infeasible/README.md): a proven infeasible model
- [all-solutions](../assets/python/all-solutions/README.md): all solutions and all optimal solutions by partitioned search
- [flow-shop](../assets/python/flow-shop/README.md): several machines, one resource variable per machine, earliest-start dispatching, a remaining-work bound
