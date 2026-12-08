"""Travelling salesperson: visit every city once, starting and ending at city 0, with the least
total distance. DP: the state is the set of unvisited cities and the current city."""
import didppy as dp

# distance[a][b]: the distance from city a to city b
distance = [
    [0, 3, 4, 2, 7],
    [3, 0, 4, 6, 3],
    [4, 4, 0, 5, 8],
    [2, 6, 5, 0, 6],
    [7, 3, 8, 6, 0],
]
n = len(distance)

model = dp.Model()  # minimisation is the default
city = model.add_object_type(number=n)
# unvisited: the cities still to visit
unvisited = model.add_set_var(object_type=city, target=list(range(1, n)))
# location: the current city
location = model.add_element_var(object_type=city, target=0)
dist = model.add_int_table(distance)

# Visit city j next.
for j in range(1, n):
    model.add_transition(dp.Transition(
        name=f"visit {j}",
        cost=dist[location, j] + dp.IntExpr.state_cost(),
        preconditions=[unvisited.contains(j)],
        effects=[(unvisited, unvisited.remove(j)), (location, j)],
    ))
# Return to city 0 once every city is visited.
model.add_transition(dp.Transition(
    name="return",
    cost=dist[location, 0] + dp.IntExpr.state_cost(),
    preconditions=[unvisited.is_empty(), location != 0],
    effects=[(location, 0)],
))
model.add_base_case([unvisited.is_empty(), location == 0])
# Lower bound: every unvisited city, and the depot if we are away, is still entered once,
# at least at its cheapest incoming distance.
min_in = model.add_int_table([min(distance[a][b] for a in range(n) if a != b) for b in range(n)])
model.add_dual_bound(min_in[unvisited] + (location != 0).if_then_else(min_in[0], 0))
# A tighter lower bound: the rest of the tour connects the current city, the unvisited cities
# and city 0, so it costs at least a minimum spanning tree over them. The tightest bound applies.
model.add_dual_bound(dp.minimum_spanning_tree(unvisited.add(location).add(0), dist))

solution = dp.CABS(model, quiet=True).search()
if solution.is_optimal:
    tour = [0] + [int(t.name.split()[1]) for t in solution.transitions if t.name != "return"] + [0]
    print("Objective:", solution.cost)
    print("Tour:", tour)
