# tiny: a DIDP model from DCP Rosetta, the pilot fixture of didp_python.
# Run it (after `pip install didppy`) on an instance file with:
#   python model_didp.py tiny.json

import didppy as dp


def create_model(instance):
    """Choose x and y in 0..n with x + y = n; when optimize is set, x + y >= n
    with x + y as small as possible. DP: choose x, then y; the state is the
    stage and the sum so far."""
    n = instance["n"]                # the largest value of x and y
    optimize = instance["optimize"]  # true: minimise x + y

    model = dp.Model(maximize=False)
    stage = model.add_object_type(number=3)
    # i: 0 while choosing x, 1 while choosing y, 2 when done
    i = model.add_element_var(object_type=stage, target=0)
    # total: x + y of the values chosen so far
    total = model.add_int_var(target=0)

    # Give the variable of this stage the value k; an optimisation pays k.
    for k in range(n + 1):
        model.add_transition(dp.Transition(
            name=f"{k}",
            cost=(k if optimize else 0) + dp.IntExpr.state_cost(),
            preconditions=[i < 2],
            effects=[(i, i + 1), (total, total + k)],
        ))
    # Both chosen, and the sum meets the requirement.
    model.add_base_case([i == 2, total >= n if optimize else total == n])
    # The cost still to come is at least 0 (minimising), at most 2n (maximising).
    model.add_dual_bound(2 * n if model.maximize else 0)

    def decode(transitions):
        x, y = (int(t.name) for t in transitions)
        return {"x": x, "y": y}

    return model, decode


if __name__ == "__main__":
    import json
    import sys

    instances = json.load(open(sys.argv[1]))
    index = 0 if len(sys.argv) <= 2 else int(sys.argv[2])

    model, decode = create_model(instances[index])
    solution = dp.CABS(model, quiet=True).search()
    if solution.is_optimal:
        for name, value in decode(solution.transitions).items():
            print(name, "=", value)
        print("objective =", solution.cost)
    elif solution.is_infeasible:
        print("No solution")
    else:
        print("No solution proven optimal")
