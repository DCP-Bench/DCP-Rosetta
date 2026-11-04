from docplex.cp.model import CpoModel
from docplex.cp.expression import integer_var
from docplex.cp.modeler import minimize


def make_model():
    model = CpoModel()
    x = integer_var(0, 10, name="x")
    y = integer_var(0, 10, name="y")
    model.add(x + y >= 7)
    model.add(minimize(2 * x + 3 * y))
    return model, {"x": x, "y": y}
