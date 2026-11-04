from docplex.cp.model import CpoModel
from docplex.cp.expression import integer_var
from docplex.cp.modeler import minimize


def build(instance):
    n = instance["n"]
    model = CpoModel()
    x = integer_var(0, n, name="x")
    y = integer_var(0, n, name="y")
    if instance["optimize"]:
        model.add(x + y >= n)
        model.add(minimize(x + y))
    else:
        model.add(x + y == n)
    return model, {"x": x, "y": y}
