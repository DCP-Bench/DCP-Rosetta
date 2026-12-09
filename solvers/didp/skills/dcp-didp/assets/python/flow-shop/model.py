"""Permutation flow shop (scheduling on several machines): every job visits machines 0, 1, ...
in that order, and every machine processes the jobs in the same order. Find the order with the
smallest makespan, the time the last job leaves the last machine.

DP: append jobs to the order one at a time, each operation as early as its job and machine
allow (for a regular objective such as the makespan, some earliest-start schedule is optimal).
The state is the set of jobs left and, per machine, the time it becomes free."""
import didppy as dp

# duration[j][k]: the processing time of job j on machine k
duration = [
    [4, 3, 6],
    [2, 5, 3],
    [6, 2, 4],
    [3, 4, 2],
]
jobs, machines = len(duration), len(duration[0])

model = dp.Model()
job = model.add_object_type(number=jobs)
todo = model.add_set_var(object_type=job, target=list(range(jobs)))  # the jobs not yet ordered
# free[k]: when machine k becomes free; earlier is never worse (a resource variable).
# One variable per machine, kept in a Python list: a state variable cannot be picked by an expression.
free = [model.add_int_resource_var(target=0, less_is_better=True) for _ in range(machines)]

# Append job j: on each machine it starts once the machine is free and the job has left the
# previous machine. Effects all read the old state, so the chain of finish times is composed
# as one expression per machine in Python.
for j in range(jobs):
    finish, done = [], 0
    for k in range(machines):
        done = dp.max(free[k], done) + duration[j][k] if k > 0 else free[0] + duration[j][0]
        finish.append(done)
    model.add_transition(dp.Transition(
        name=f"job {j}",
        cost=dp.max(finish[-1], dp.IntExpr.state_cost()),  # the makespan is the largest finish time
        preconditions=[todo.contains(j)],
        effects=[(todo, todo.remove(j))] + [(free[k], finish[k]) for k in range(machines)],
    ))
model.add_base_case([todo.is_empty()])
# Lower bound on the makespan still to come: each machine must still process the jobs left.
work = [model.add_int_table([duration[j][k] for j in range(jobs)]) for k in range(machines)]
bound = 0
for k in range(machines):
    bound = dp.max(bound, free[k] + work[k][todo])
model.add_dual_bound(bound)

solver = dp.CABS(model, f_operator=dp.FOperator.Max, quiet=True)
solution = solver.search()
if solution.is_optimal:
    print("Objective:", solution.cost)
    print("Order:", [int(t.name.split()[1]) for t in solution.transitions])
