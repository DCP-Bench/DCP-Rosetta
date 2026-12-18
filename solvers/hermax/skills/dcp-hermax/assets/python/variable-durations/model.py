# Two tasks share one machine; the first can be sped up at a cost. Meet the deadline cheaply.
from hermax.model import Model

NORMAL = 4          # how long task A takes when it is not sped up
FASTEST = 2         # the shortest A can be made
COST_PER_UNIT = 3   # price of each time unit taken off A
OTHER = 3           # how long task B takes (fixed)
DEADLINE = 6        # both tasks must be done by then

m = Model()
# duration[0] is how long A runs (a decision); B always runs OTHER
duration_a = m.int("duration_a", FASTEST, NORMAL)
# start[i] is when task i starts
start = m.int_vector("start", 2, 0, DEADLINE)

# The machine runs one task at a time. Durations (and demands, and the capacity) may be
# variables as well as numbers.
m &= m.cumulative(start, [duration_a, OTHER], [1, 1], 1)
# Both tasks end by the deadline.
m &= (start[0] + duration_a <= DEADLINE)
m &= (start[1] + OTHER <= DEADLINE)
# Pay for the time taken off A.
m.obj += COST_PER_UNIT * (NORMAL - duration_a)

r = m.solve()
if r.status != "optimum":
    raise SystemExit(f"status: {r.status}")
print(f"A runs {r[duration_a]}")
print(f"Cost: {r.cost}")
