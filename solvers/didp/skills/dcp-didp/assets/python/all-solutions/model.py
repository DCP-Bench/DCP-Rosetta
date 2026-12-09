"""All solutions, and all optimal solutions: every way to pick numbers that add up to a target,
then every pick of fewest numbers.

DIDP returns one solution per search, so the search is partitioned (Lawler): once a solution
d[0], ..., d[k-1] is found, every other solution of the same part agrees with it up to some
step j and differs at step j. Each such part is solved by a model in which the steps before j
are fixed and step j avoids the decisions already found there. Fixing a step is done by adding
only the allowed transitions for it, so no transition has to be changed afterwards.
"""
import didppy as dp

numbers = [3, 5, 2, 8, 4, 6]  # numbers[i]: the i-th number
target = 10                    # the sum to reach
n = len(numbers)


def build(prefix, avoid, count_numbers):
    """The model of one part: the first len(prefix) decisions are fixed to prefix, the next one
    avoids every decision in avoid. A decision is 1 (take number i) or 0 (leave it).
    count_numbers: minimise the numbers taken instead of only satisfying the sum."""
    model = dp.Model()
    item = model.add_object_type(number=n + 1)
    i = model.add_element_var(object_type=item, target=0)  # the next number to decide on
    total = model.add_int_var(target=0)                    # the sum chosen so far
    for step in range(n):
        for decision in (1, 0):
            if step < len(prefix) and decision != prefix[step]:
                continue  # this step is fixed to the prefix
            if step == len(prefix) and decision in avoid:
                continue  # this step must differ from the solutions already found
            model.add_transition(dp.Transition(
                name=f"{step} {decision}",
                cost=(decision if count_numbers else 0) + dp.IntExpr.state_cost(),
                preconditions=[i == step, total + decision * numbers[step] <= target],
                effects=[(i, i + 1), (total, total + decision * numbers[step])],
            ))
    model.add_base_case([i == n, total == target])
    rest = model.add_int_table([sum(numbers[k:]) for k in range(n + 1)])
    model.add_state_constr(total + rest[i] >= target)  # prune states that cannot reach the target
    model.add_dual_bound(0)
    return model


def solve(prefix, avoid, count_numbers):
    """The decisions of an optimal solution of one part with its cost, or None."""
    solution = dp.CABS(build(prefix, avoid, count_numbers), quiet=True).search()
    if solution.cost is None:
        return None
    return [int(t.name.split()[1]) for t in solution.transitions], solution.cost


def all_solutions(count_numbers=False, optimum=None):
    """Every solution once; with optimum, only the solutions of that cost."""
    found = []
    parts = [((), frozenset())]
    while parts:
        prefix, avoid = parts.pop()
        result = solve(prefix, avoid, count_numbers)
        if result is None or (optimum is not None and result[1] != optimum):
            continue  # this part has no (optimal) solution
        decisions = result[0]
        found.append(decisions)
        # The rest of this part: agree on decisions[:j], differ at step j.
        for j in range(len(prefix), n):
            already = avoid if j == len(prefix) else frozenset()
            parts.append((tuple(decisions[:j]), already | {decisions[j]}))
    return found


def picked(decisions):
    return [numbers[k] for k in range(n) if decisions[k] == 1]


every = all_solutions()
print("Solutions:", len(every), sorted(picked(d) for d in every))
best = solve((), frozenset(), count_numbers=True)[1]
fewest = all_solutions(count_numbers=True, optimum=best)
print("Optimal solutions:", len(fewest), "with", best, "numbers:", sorted(picked(d) for d in fewest))
