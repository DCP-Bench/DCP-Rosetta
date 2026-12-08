"""Bottleneck sequencing: order the tasks so that the largest changeover between two
consecutive tasks is as small as possible. The objective is a maximum, not a sum, so each
transition combines with dp.max and the solver needs f_operator=dp.FOperator.Max."""
import didppy as dp

# changeover[a][b]: the changeover time when task b follows task a
changeover = [
    [0, 5, 2, 9],
    [5, 0, 6, 3],
    [2, 6, 0, 4],
    [9, 3, 4, 0],
]
n = len(changeover)

model = dp.Model()
task = model.add_object_type(number=n)
todo = model.add_set_var(object_type=task, target=list(range(n)))
last = model.add_element_var(object_type=task, target=0)  # the task done last
started = model.add_int_var(target=0)                     # 1 once the first task is placed
c = model.add_int_table(changeover)

for j in range(n):
    # The first task costs nothing.
    model.add_transition(dp.Transition(
        name=f"first {j}",
        cost=dp.max(0, dp.IntExpr.state_cost()),
        preconditions=[started == 0],
        effects=[(todo, todo.remove(j)), (last, j), (started, 1)],
    ))
    # Every later task: the largest changeover so far.
    model.add_transition(dp.Transition(
        name=f"next {j}",
        cost=dp.max(c[last, j], dp.IntExpr.state_cost()),
        preconditions=[started == 1, todo.contains(j)],
        effects=[(todo, todo.remove(j)), (last, j)],
    ))
model.add_base_case([todo.is_empty()])
model.add_dual_bound(0)

solver = dp.CABS(model, f_operator=dp.FOperator.Max, quiet=True)
solution = solver.search()
if solution.is_optimal:
    print("Objective:", solution.cost)
    print("Order:", [int(t.name.split()[1]) for t in solution.transitions])
