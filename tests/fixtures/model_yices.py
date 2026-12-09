# tiny: a Yices (Python) model, the pilot fixture of the yices_python integration.
# Run it on an instance file (after installing the Yices 2 library and `pip install yices numpy`):
#   python model_yices.py instances.json

from yices import Context, Terms, Types


def create_model(instance):
    """Two integers in 0..n that sum to n."""
    n = instance["n"]  # the upper bound and the sum
    x = Terms.new_uninterpreted_term(Types.int_type(), "x")
    y = Terms.new_uninterpreted_term(Types.int_type(), "y")
    context = Context()
    # Yices integers are unbounded, so the bounds the reference declares must be added.
    context.assert_formulas([Terms.arith_geq_atom(x, Terms.integer(0)), Terms.arith_leq_atom(x, Terms.integer(n)),
                             Terms.arith_geq_atom(y, Terms.integer(0)), Terms.arith_leq_atom(y, Terms.integer(n)),
                             Terms.arith_eq_atom(Terms.add(x, y), Terms.integer(n))])
    return context, {"x": x, "y": y}


if __name__ == "__main__":
    import json
    import sys
    import numpy as np
    from yices import Model, Status

    instances = json.load(open(sys.argv[1]))
    index = 0 if len(sys.argv) <= 2 else int(sys.argv[2])

    context, outputs = create_model(instances[index])
    status = context.check_context()

    if status == Status.SAT:
        model_value = np.vectorize(Model.from_context(context, 1).get_value)  # make it work on nested terms
        for name, output in outputs.items():
            print(name, "=", model_value(output))
    else:
        print("No solution:", Status.name(status))
