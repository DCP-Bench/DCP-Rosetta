# DIDP (Python) — Python (didppy), dynamic programming solved by heuristic state-space search

## Minimal working example (knapsack)
```python
import didppy as dp
values, weights, capacity = [6, 10, 12], [1, 2, 3], 5
model = dp.Model(maximize=True)
item = model.add_object_type(number=3)
i = model.add_element_var(object_type=item, target=0)
room = model.add_int_resource_var(target=capacity, less_is_better=False)
v = model.add_int_table(values)
w = model.add_int_table(weights)
model.add_transition(dp.Transition(name="pack", cost=v[i] + dp.IntExpr.state_cost(), preconditions=[i < 3, w[i] <= room], effects=[(i, i + 1), (room, room - w[i])]))
model.add_transition(dp.Transition(name="skip", cost=dp.IntExpr.state_cost(), preconditions=[i < 3], effects=[(i, i + 1)]))
model.add_base_case([i == 3])
model.add_dual_bound(sum(values))
solution = dp.CABS(model, quiet=True).search()
print(solution.cost, [t.name == "pack" for t in solution.transitions])
```

## API
- **State variables:** `obj = model.add_object_type(number=n)`; `model.add_element_var(object_type=obj, target=0)` (unsigned: `e - 1` at 0 wraps); `model.add_set_var(object_type=obj, target=[...])`; `model.add_int_var(target=0)` (32-bit); `model.add_int_resource_var(target=c, less_is_better=False)`; `model.add_int_state_fun(expr)` (derived value)
- **Data:** `model.add_int_table(list)` (1-3-D), `add_bool_table`, `add_set_table(lists, object_type=obj)`; lookup `t[e]`, `t[e, j]` (never `t[e][j]`; index by element vars and ints only); sum over a set `t[s]`, `t[e, s]`; `t.max(s)`, `t.min(s)`; `model.create_set_const(object_type=obj, value=[...])`
- **Conditions:** comparisons combined with `&`, `|`, `~` (never `and`/`or`/`if`); `cond.if_then_else(a, b)`; `s.contains(j)`, `s.is_empty()`, `s.len()`; `x = model.add_local_var()` then `s.filter(x, cond)`, `s.sum(x, expr)`
- **Arithmetic:** `+ - * // %`, `abs(e)`, `dp.max(a, b)`, `dp.min(a, b)` (not built-in `max`); element and int expressions do not mix (bridge with `int_table[e]`)
- **Transitions:** `model.add_transition(dp.Transition(name=str, cost=x + dp.IntExpr.state_cost(), preconditions=[...], effects=[(var, expr), ...]))`; effects read the old state; set effects `s.add(j)`, `s.remove(j)`; omitted cost adds 0; `forced=True`
- **Model end:** `model.add_base_case([conds], cost=expr)`; `model.add_state_constr(cond)`; `model.add_dual_bound(expr)` (lower bound when minimising, upper when maximising; must be valid)
- **Objectives and solving:** `dp.Model(maximize=True)`; `solver = dp.CABS(model, f_operator=dp.FOperator.Max, time_limit=60, quiet=True)` (`f_operator` matches every cost form: `Plus` default, `Max`, `Min`, `Product`); `solution = solver.search()`; `solution.cost`, `.is_optimal`, `.is_infeasible`, `.transitions` (read `t.name`); `t.apply(state, model)` replays from `model.target_state`

## Efficient modelling
Once the model is correct, these often help DIDP (CABS, complete anytime beam search):
- **Dual bound:** `add_dual_bound(dp.minimum_spanning_tree(unvisited.add(loc).add(0), dist))`, remaining value, remaining work; CABS prunes on g + bound, so `0` proves optimality slowly.
- **Small state:** time or load derived from a set with `add_int_state_fun(p[done])` needs no extra variable; equal states merge.
- **Dominance:** `add_int_resource_var(less_is_better=...)` for capacity left or a time where one side is never worse.
- **Depth:** when each transition shrinks a set or advances an element index, every solution has the same depth, and CABS layers by depth.
- **Order symmetry:** for interchangeable choices, a precondition such as `e >= last` fixes their order, e.g. open colours in order.
- **Forced moves:** `add_transition(t, forced=True)` for a move that is always right when applicable.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://didppy.readthedocs.io/en/stable/
