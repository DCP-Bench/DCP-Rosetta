import optalcp as cp


def create_model(instance):
    n = instance["n"]
    model = cp.Model()
    x = model.int_var(0, n, name="x")
    y = model.int_var(0, n, name="y")
    if instance["optimize"]:
        model.enforce(x + y >= n)
        model.minimize(x + y)
    else:
        model.enforce(x + y == n)
    return model, {"x": x, "y": y}
