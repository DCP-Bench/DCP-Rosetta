"""Subset sum (satisfy): choose numbers that add up exactly to the target.

A satisfaction problem in DIDP: transitions keep the default cost (the path cost stays 0), so
any path to a base case is optimal and the first one found is returned."""
import didppy as dp

numbers = [8, 6, 7, 5, 3, 10, 9]  # numbers[i]: the i-th number
target = 15                         # the sum to reach
n = len(numbers)

model = dp.Model()
item = model.add_object_type(number=n)
i = model.add_element_var(object_type=item, target=0)  # the next number to decide on
total = model.add_int_var(target=0)                    # the sum of the numbers chosen so far
number = model.add_int_table(numbers)

# Choose number i, if the sum stays within the target.
model.add_transition(dp.Transition(
    name="take",
    preconditions=[i < n, total + number[i] <= target],
    effects=[(i, i + 1), (total, total + number[i])],
))
# Leave number i out.
model.add_transition(dp.Transition(name="leave", preconditions=[i < n], effects=[(i, i + 1)]))
# Done once every number is decided and the sum is exact.
model.add_base_case([i == n, total == target])
# Prune dead ends: a state that cannot reach the target any more, even by taking every
# number still undecided, is rejected (with no objective, nothing else prunes).
rest = model.add_int_table([sum(numbers[k:]) for k in range(n + 1)])
model.add_state_constr(total + rest[i] >= target)

solution = dp.CABS(model, quiet=True).search()
if solution.is_infeasible:
    print("No subset sums to", target)
else:
    chosen = [numbers[k] for k, t in enumerate(solution.transitions) if t.name == "take"]
    print("Chosen:", chosen, "sum", sum(chosen))
