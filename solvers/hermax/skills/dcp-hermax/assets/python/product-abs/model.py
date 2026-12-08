# Two integers with a given product that are as close to opposite as possible.
from hermax.model import Model

LOW, HIGH = -6, 6   # both numbers lie in this range
PRODUCT = -12       # the required product x * y

m = Model()
# x and y are the two numbers
x = m.int("x", LOW, HIGH)
y = m.int("y", LOW, HIGH)

# Their product is the required one. `x * y` is not allowed between two variables;
# `m.product` returns an integer that equals it.
m &= (m.product(x, y) == PRODUCT)
# Minimise how far their sum is from zero: `m.abs` takes an absolute value, also in the objective.
m.obj += m.abs(x + y)

r = m.solve()
if r.status != "optimum":
    raise SystemExit(f"status: {r.status}")
print(f"Product: {r[x] * r[y]}")
print(f"Distance from opposite: {abs(r[x] + r[y])}")
