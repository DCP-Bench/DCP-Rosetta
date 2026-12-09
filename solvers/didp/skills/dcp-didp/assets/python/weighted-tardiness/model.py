"""Single-machine scheduling: order the jobs on one machine to minimise the total weighted
tardiness. DP: the state is the set of jobs already scheduled; the current time is a function
of that set (the sum of their processing times), so it is not a state variable of its own."""
import didppy as dp

processing = [3, 2, 4, 1, 3]  # processing[j]: the duration of job j
due = [4, 3, 9, 2, 8]         # due[j]: the due date of job j
weight = [2, 1, 3, 4, 1]      # weight[j]: the cost per time unit job j finishes late
n = len(processing)

model = dp.Model()
job = model.add_object_type(number=n)
scheduled = model.add_set_var(object_type=job, target=[])  # the jobs already sequenced
p = model.add_int_table(processing)
# The machine is busy until the sum of the processing times of the scheduled jobs.
now = model.add_int_state_fun(p[scheduled])

# Schedule job j next: it finishes at now + p[j] and pays weight * lateness.
for j in range(n):
    model.add_transition(dp.Transition(
        name=f"job {j}",
        cost=weight[j] * dp.max(0, now + processing[j] - due[j]) + dp.IntExpr.state_cost(),
        preconditions=[~scheduled.contains(j)],
        effects=[(scheduled, scheduled.add(j))],
    ))
all_jobs = model.create_set_const(object_type=job, value=list(range(n)))
model.add_base_case([scheduled == all_jobs])
model.add_dual_bound(0)  # tardiness is never negative

solution = dp.CABS(model, quiet=True).search()
if solution.is_optimal:
    order = [int(t.name.split()[1]) for t in solution.transitions]
    # Start times follow from the order.
    time, start = 0, [0] * n
    for j in order:
        start[j], time = time, time + processing[j]
    print("Objective:", solution.cost)
    print("Order:", order, "Starts:", start)
