"""0/1 knapsack: pack items of maximum total value without exceeding the capacity.

DP: decide the items one by one; the state is the next item and the remaining capacity.
Reads a JSON file (default: data.json beside this file) with keys values, weights, capacity.
"""
import json
import sys
from pathlib import Path

import didppy as dp

path = sys.argv[1] if len(sys.argv) > 1 else Path(__file__).with_name("data.json")
data = json.load(open(path))
values = data["values"]      # values[i]: the value of item i
weights = data["weights"]    # weights[i]: the weight of item i
capacity = data["capacity"]  # the most weight the knapsack holds
n = len(values)

model = dp.Model(maximize=True)
item = model.add_object_type(number=n)
# i: the next item to decide on
i = model.add_element_var(object_type=item, target=0)
# room: the capacity left; more room is never worse (a resource variable enables dominance)
room = model.add_int_resource_var(target=capacity, less_is_better=False)
value = model.add_int_table(values)
weight = model.add_int_table(weights)

# Pack item i if it fits: gain its value.
pack = dp.Transition(
    name="pack",
    cost=value[i] + dp.IntExpr.state_cost(),
    preconditions=[i < n, weight[i] <= room],
    effects=[(i, i + 1), (room, room - weight[i])],
)
model.add_transition(pack)
# Leave item i out.
skip = dp.Transition(
    name="skip",
    cost=dp.IntExpr.state_cost(),
    preconditions=[i < n],
    effects=[(i, i + 1)],
)
model.add_transition(skip)
# Every item decided: nothing more to gain.
model.add_base_case([i == n])
# Upper bound for a maximisation: the value of all items still undecided.
remaining_value = model.add_int_table([sum(values[k:]) for k in range(n + 1)])
model.add_dual_bound(remaining_value[i])

solver = dp.CABS(model, quiet=True)
solution = solver.search()
if solution.is_infeasible:
    print("Infeasible")
elif solution.is_optimal:
    taken = [t.name == "pack" for t in solution.transitions]
    print("Objective:", solution.cost)
    print("Packed:", [k for k in range(n) if taken[k]])
else:
    print("Not proven optimal; best found:", solution.cost)
