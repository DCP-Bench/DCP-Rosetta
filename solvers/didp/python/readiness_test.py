"""Readiness checks for the didp_python integration and its current image.

Drives the repository evaluator against real containers, prints a JSON object
mapping check name to Boolean on stdout, and exits nonzero if any check failed.
`python -m generation.readiness check --solver didp_python` runs this and keeps
its output as the readiness evidence.

Submissions define create_model(instance) -> (didppy.Model, decode), where
decode(transitions) returns the declared outputs (see CONTRACT.md). Most fixtures
choose values in stages: transition "set k" at stage i gives variable i the value k.
"""
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from evaluation import evaluate, improving_incumbents, incumbents_with_values
from evaluation.execution import image_identity
from evaluation.results import EvaluationError

SOLVER = "didp_python"

# A tiny trusted reference, kept here so this script does not depend on the
# test suite. n=2 gives x+y==2 exactly three solutions.
REFERENCE = '''
# Data
n = 2
optimize = False
# End of data
import cpmpy as cp
import json
x = cp.intvar(0, n, name="x")
y = cp.intvar(0, n, name="y")
model = cp.Model(x + y >= n if optimize else x + y == n)
if optimize:
    model.minimize(x + y)
model.solve()
solution = {"x": int(x.value()), "y": y.value()}
print(json.dumps(solution))
'''
OPTIMIZING = REFERENCE.replace("optimize = False", "optimize = True")
MAXIMIZING = OPTIMIZING.replace("model.minimize", "model.maximize")

# Two stages: stage 0 sets x, stage 1 sets y, each to a value k in 0..n with cost COST(k).
# The base case requires BASE on the running sum s = x + y.
TWO_STAGES = '''import didppy as dp


def create_model(instance):
    n = instance["n"]
    model = dp.Model(maximize=MAXIMIZE)
    stage = model.add_object_type(number=3)
    i = model.add_element_var(object_type=stage, target=0)
    s = model.add_int_var(target=0)
    for k in range(n + 1):
        model.add_transition(dp.Transition(name=f"set {k}", cost=COST,
                                           preconditions=[i < 2], effects=[(i, i + 1), (s, s + k)]))
    model.add_base_case([i == 2, BASE]BASE_COST)
    model.add_dual_bound(BOUND)

    def decode(transitions):
        x, y = (int(t.name.split()[1]) for t in transitions)
        return {"x": x, "y": y}

    return model, decode
'''


def two_stages(maximize=False, cost="dp.IntExpr.state_cost()", base="s == n", base_cost="", bound="0"):
    return (TWO_STAGES.replace("MAXIMIZE", str(maximize)).replace("COST", cost, 1)
            .replace("BASE_COST", base_cost).replace("BASE]", base + "]").replace("BOUND", bound))


GOOD = two_stages()
MINIMIZING = two_stages(cost="k + dp.IntExpr.state_cost()", base="s >= n")
MAXIMIZING_SUBMISSION = two_stages(maximize=True, cost="k + dp.IntExpr.state_cost()", base="s >= n",
                                   bound="2 * n")
MALFORMED = "def create_model(instance):\n    return None, {}\n"
UNSATISFIABLE = two_stages(base="s == 2 * n + 1")
SLOW = "import time\ndef create_model(instance):\n    time.sleep(120)\n"
ISOLATED = ("import os, socket\n" + GOOD.replace(
    '    n = instance["n"]\n',
    '    assert os.getuid() != 0, "container runs as root"\n'
    '    assert sorted(os.listdir("/input")) == ["model.py", "request.json"], "unexpected /input"\n'
    '    assert not os.path.exists("/dataset"), "dataset is visible to the candidate"\n'
    '    probe = socket.socket()\n'
    '    probe.settimeout(0.5)\n'
    '    assert probe.connect_ex(("1.1.1.1", 443)) != 0, "network reachable"\n'
    '    n = instance["n"]\n'))

# ---------------------------------------------------------------------------
# Bug-class checks (readiness level 2).

# optimization_timeout: the reference is easy (minimise x, optimum n); the submission sets x
# and then adds an unrelated 60-city travelling salesperson tour to its cost, with no dual bound,
# so CABS finds a solution at once but cannot prove the optimum within 3 s. A correct runner
# emits nothing.
EASY_MIN = """
# Data
n = 2
# End of data
import cpmpy as cp
import json
x = cp.intvar(0, 10, name="x")
model = cp.Model(x >= n)
model.minimize(x)
model.solve()
solution = {"x": int(x.value())}
print(json.dumps(solution))
"""
UNPROVABLE = '''import random
import didppy as dp


def create_model(instance):
    rng = random.Random(7)
    m = 60
    distance = [[0 if a == b else rng.randint(1, 1000) for b in range(m)] for a in range(m)]
    model = dp.Model()
    city = model.add_object_type(number=m)
    unvisited = model.add_set_var(object_type=city, target=list(range(1, m)))
    location = model.add_element_var(object_type=city, target=0)
    chosen = model.add_int_var(target=-1)
    d = model.add_int_table(distance)
    for k in range(instance["n"], 11):
        model.add_transition(dp.Transition(name=f"x {k}", cost=1000000 * k + dp.IntExpr.state_cost(),
                                           preconditions=[chosen == -1], effects=[(chosen, k)]))
    for j in range(1, m):
        model.add_transition(dp.Transition(name=f"visit {j}", cost=d[location, j] + dp.IntExpr.state_cost(),
            preconditions=[chosen >= 0, unvisited.contains(j)],
            effects=[(unvisited, unvisited.remove(j)), (location, j)]))
    model.add_base_case([chosen >= 0, unvisited.is_empty()], cost=d[location, 0])
    model.add_dual_bound(0)

    def decode(transitions):
        return {"x": int(transitions[0].name.split()[1])}

    return model, decode
'''
# minimization_step_one: the optimum is n - 1. CABS proves optima itself (the runner never
# bounds the cost), so this guards against a runner that would.
STEP_REF = EASY_MIN.replace("x >= n", "x >= n - 1")
STEP = '''import didppy as dp


def create_model(instance):
    model = dp.Model()
    x = model.add_int_var(target=-1)
    for k in range(instance["n"] - 1, 11):
        model.add_transition(dp.Transition(name=f"x {k}", cost=k + dp.IntExpr.state_cost(),
                                           preconditions=[x == -1], effects=[(x, k)]))
    model.add_base_case([x >= 0])
    model.add_dual_bound(0)
    return model, lambda transitions: {"x": int(transitions[0].name.split()[1])}
'''
# output_shapes: a three-level integer array, a Boolean matrix and a value beyond 32 bits.
SHAPES_REF = """
# Data
n = 2
# End of data
import cpmpy as cp
import json
cube = cp.intvar(0, 10, shape=(2, 2, 2), name="cube")
grid = cp.boolvar(shape=(2, 2), name="grid")
big = cp.intvar(0, 40000000000, name="big")
model = cp.Model([cube[i, j, k] == i + j + k + n for i in range(2) for j in range(2) for k in range(2)],
                 [grid[i, j] == (i == j) for i in range(2) for j in range(2)],
                 big == 30000000000 + n)
model.solve()
solution = {"cube": cube.value().tolist(), "grid": grid.value().tolist(), "big": int(big.value())}
print(json.dumps(solution))
"""
SHAPES = '''import didppy as dp


def create_model(instance):
    n = instance["n"]
    model = dp.Model()
    done = model.add_int_var(target=0)
    model.add_transition(dp.Transition(name="finish", preconditions=[done == 0], effects=[(done, 1)]))
    model.add_base_case([done == 1])

    def decode(transitions):
        return {"cube": [[[i + j + k + n for k in range(2)] for j in range(2)] for i in range(2)],
                "grid": [[i == j for j in range(2)] for i in range(2)],
                "big": 30000000000 + n}

    return model, decode
'''
# instance_shapes: ragged rows, rows of mixed types, a string field the model ignores,
# and name/note keys, on two instances with different shapes.
SHAPED_REF = """
# Data
n = 2
rows = [[1], [2, 3]]
mixed = [[1, "a"], [2, "b"]]
label = "first"
# End of data
import cpmpy as cp
import json
total = cp.intvar(0, 1000, name="total")
key = cp.intvar(0, 1000, name="key")
model = cp.Model(total == n + sum(sum(row) for row in rows), key == sum(row[0] for row in mixed))
model.solve()
solution = {"total": int(total.value()), "key": int(key.value())}
print(json.dumps(solution))
"""
SHAPED_INSTANCE = {"n": 3, "rows": [[4, 5, 6], [], [1]], "mixed": [[3, "c"]], "label": "second",
                   "name": "readiness", "note": "ragged rows, mixed rows, an unused string"}
SHAPED = '''import didppy as dp


def create_model(instance):
    rows = instance["rows"]
    model = dp.Model()
    row = model.add_object_type(number=len(rows) + 1)
    i = model.add_element_var(object_type=row, target=0)
    total = model.add_int_var(target=instance["n"])
    row_sum = model.add_int_table([sum(r) for r in rows] + [0])
    model.add_transition(dp.Transition(name="row", preconditions=[i < len(rows)],
                                       effects=[(i, i + 1), (total, total + row_sum[i])]))
    model.add_base_case([i == len(rows)])

    def decode(transitions):
        state = model.target_state
        for t in transitions:
            state = t.apply(state, model)
        return {"total": state[total], "key": sum(r[0] for r in instance["mixed"])}

    return model, decode
'''
# error_detail: didppy panics during the search (a set element beyond its object type);
# the evaluator must report execution_error with didppy's own message.
FAILING = '''import didppy as dp


def create_model(instance):
    model = dp.Model()
    thing = model.add_object_type(number=2)
    chosen = model.add_set_var(object_type=thing, target=[])
    model.add_transition(dp.Transition(name="add", preconditions=[chosen.is_empty()],
                                       effects=[(chosen, chosen.add(instance["n"] + 5))]))
    model.add_base_case([chosen.len() == 1])
    return model, lambda transitions: {"x": 0, "y": instance["n"]}
'''
# stray_stdout: the model prints, while loading, building and decoding.
CHATTY = "print('loading the model')\n" + GOOD.replace(
    '    n = instance["n"]\n', '    print("building for n =", instance["n"])\n    n = instance["n"]\n', 1).replace(
    "    def decode(transitions):\n", "    def decode(transitions):\n        print('decoding', len(transitions))\n")
# large_model: 3000 Booleans chosen one by one, their sum fixed, all reported as an output.
LARGE_REF = """
# Data
n = 1500
# End of data
import cpmpy as cp
import json
b = cp.boolvar(shape=3000, name="b")
count = cp.intvar(0, 3000, name="count")
model = cp.Model(count == cp.sum(b), count == n)
model.solve()
solution = {"b": b.value().tolist(), "count": int(count.value())}
print(json.dumps(solution))
"""
LARGE = '''import didppy as dp


def create_model(instance):
    size, n = 3000, instance["n"]
    model = dp.Model()
    position = model.add_object_type(number=size + 1)
    i = model.add_element_var(object_type=position, target=0)
    count = model.add_int_var(target=0)
    left = model.add_int_table([size - k for k in range(size + 1)])
    model.add_transition(dp.Transition(name="1", preconditions=[i < size, count < n],
                                       effects=[(i, i + 1), (count, count + 1)]))
    model.add_transition(dp.Transition(name="0", preconditions=[i < size, left[i] > n - count],
                                       effects=[(i, i + 1)]))
    model.add_base_case([i == size, count == n])

    def decode(transitions):
        b = [t.name == "1" for t in transitions]
        return {"b": b, "count": sum(b)}

    return model, decode
'''

# objective_values: every reported objective is the problem's own value. A maximisation whose
# objective has a constant term (in the base case cost), and a minimisation with a negative optimum.
OBJECTIVE_MAX_REF = """
# Data
n = 2
# End of data
import cpmpy as cp
import json
x = cp.intvar(0, n, name="x")
y = cp.intvar(0, n, name="y")
model = cp.Model(x + y <= n)
model.maximize(3 + x + y)
model.solve()
solution = {"x": int(x.value()), "y": int(y.value())}
print(json.dumps(solution))
"""
OBJECTIVE_MIN_REF = OBJECTIVE_MAX_REF.replace("x + y <= n", "x + y >= 1").replace(
    "model.maximize(3 + x + y)", "model.minimize(x - 2 * y - 4)")
OBJECTIVE_MAX = two_stages(maximize=True, cost="k + dp.IntExpr.state_cost()", base="s <= n",
                           base_cost=", cost=3", bound="3 + 2 * n")
# x at stage 0 costs k, y at stage 1 costs -2k; the base case adds -4. The dual bound is a valid
# lower bound per stage (the cheapest remaining choices).
OBJECTIVE_MIN = two_stages(cost="(i == 0).if_then_else(k, -2 * k) + dp.IntExpr.state_cost()", base="s >= 1",
                           base_cost=", cost=-4",
                           bound="(i == 2).if_then_else(-4, -2 * n - 4)")

# max_cost: a bottleneck objective, minimise max(x, y) with x + y >= n: dp.max costs, which the
# runner must solve with CABS's Max operator.
MAX_COST_REF = OPTIMIZING.replace("model.minimize(x + y)", "model.minimize(cp.max([x, y]))")
MAX_COST = two_stages(cost="dp.max(k, dp.IntExpr.state_cost())", base="s >= n")

# incumbents, incumbents_maximize, incumbent_values: a knapsack on which CABS (initial beam 1)
# finds a non-optimal first solution and improves it: packed value maximised, and the value left
# behind minimised (sum(values) - packed).
KNAPSACK_REF = """
# Data
capacity = 16
# End of data
import cpmpy as cp
import json
weights = [3, 10, 6, 13, 4, 5, 9, 7]
values = [2, 7, 12, 4, 6, 3, 11, 8]
x = cp.boolvar(shape=8, name="x")
model = cp.Model(cp.sum(x * weights) <= capacity)
model.DIRECTION(OBJECTIVE)
model.solve()
solution = {"x": [bool(v) for v in x.value()]}
print(json.dumps(solution))
"""
LEFT_BEHIND = ("minimize", "sum(values) - cp.sum(x * values)")
PACKED = ("maximize", "cp.sum(x * values)")
KNAPSACK = '''import didppy as dp


def create_model(instance):
    weights = [3, 10, 6, 13, 4, 5, 9, 7]
    values = [2, 7, 12, 4, 6, 3, 11, 8]
    n = len(values)
    model = dp.Model(maximize=MAXIMIZE)
    item = model.add_object_type(number=n + 1)
    i = model.add_element_var(object_type=item, target=0)
    room = model.add_int_var(target=instance["capacity"])
    v = model.add_int_table(values + [0])
    w = model.add_int_table(weights + [0])
    model.add_transition(dp.Transition(name="pack", cost=PACK + dp.IntExpr.state_cost(),
        preconditions=[i < n, w[i] <= room], effects=[(i, i + 1), (room, room - w[i])]))
    model.add_transition(dp.Transition(name="skip", cost=SKIP + dp.IntExpr.state_cost(),
        preconditions=[i < n], effects=[(i, i + 1)]))
    model.add_base_case([i == n])
    model.add_dual_bound(BOUND)
    return model, lambda transitions: {"x": [t.name == "pack" for t in transitions]}
'''


def knapsack(maximize):
    if maximize:
        return (KNAPSACK.replace("MAXIMIZE", "True").replace("PACK", "v[i]", 1).replace("SKIP + ", "", 1)
                .replace("BOUND", "sum(values)"))
    return (KNAPSACK.replace("MAXIMIZE", "False").replace("PACK + ", "", 1).replace("SKIP", "v[i]", 1)
            .replace("BOUND", "0"))


def knapsack_ref(direction, objective):
    return KNAPSACK_REF.replace("DIRECTION", direction).replace("OBJECTIVE", objective)


# standalone_block: a standalone run block at the end that would fail if the runner executed it
# (it reads a file named on the command line).
STANDALONE = GOOD + (
    "\n\nif __name__ == '__main__':\n"
    "    import json\n"
    "    import sys\n"
    "    instances = json.load(open(sys.argv[1]))\n"
    "    model, decode = create_model(instances[0])\n"
    "    solution = dp.CABS(model, quiet=True).search()\n"
    "    print(decode(solution.transitions))\n")


def main():
    results = {}
    with tempfile.TemporaryDirectory(prefix="dcp_readiness_") as directory:
        temp = Path(directory)

        def candidate(name, source):
            path = temp / name
            path.write_text(source, encoding="utf-8")
            return path

        def check(name, source, reference=REFERENCE, expected=None, **kwargs):
            result = evaluate(candidate(f"{name}.py", source), "readiness", SOLVER,
                              reference_source=reference, **kwargs)
            results[name] = result["accepted"] if expected is None else (
                not result["accepted"] and result["reason"] in expected)
            return result

        check("satisfaction", GOOD)
        check("changed_instances", GOOD, instances=[{"n": 3, "optimize": False}], instance_count=2)
        check("unsupported_enumeration", GOOD, expected={"unsupported_capability"}, solution_limit=3)
        check("minimization", MINIMIZING, reference=OPTIMIZING)
        check("maximization", MAXIMIZING_SUBMISSION, reference=MAXIMIZING)
        check("isolation", ISOLATED)
        check("malformed_output", MALFORMED, expected={"execution_error", "invalid_output"})
        check("empty_output", UNSATISFIABLE, expected={"no_solution"})
        check("timeout_cleanup", SLOW, expected={"execution_timeout"}, execution_timeout=2)

        # Bug-class checks (readiness level 2).
        result = evaluate(candidate("optimization_timeout.py", UNPROVABLE), "readiness", SOLVER,
                          reference_source=EASY_MIN, execution_timeout=3)
        results["optimization_timeout"] = (result["reason"] == "execution_timeout"
                                           and all(item.get("solutions_received", 0) == 0
                                                   for item in result["instances"]))
        check("minimization_step_one", STEP, reference=STEP_REF)
        check("output_shapes", SHAPES, reference=SHAPES_REF)
        check("instance_shapes", SHAPED, reference=SHAPED_REF, instances=[SHAPED_INSTANCE], instance_count=2)
        result = evaluate(candidate("error_detail.py", FAILING), "readiness", SOLVER, reference_source=REFERENCE)
        results["error_detail"] = (result["reason"] == "execution_error"
                                   and "fixbitset" in json.dumps(result))
        check("stray_stdout", CHATTY)
        check("large_model", LARGE, reference=LARGE_REF, execution_timeout=120, reference_timeout=120)
        check("standalone_block", STANDALONE)
        maximised = check("objective_values", OBJECTIVE_MAX, reference=OBJECTIVE_MAX_REF)
        minimised = check("objective_values", OBJECTIVE_MIN, reference=OBJECTIVE_MIN_REF)
        results["objective_values"] = maximised["accepted"] and minimised["accepted"]
        check("max_cost", MAX_COST, reference=MAX_COST_REF)
        # CABS's search_next reports each improving solution; the runner reports its path cost.
        results["incumbents"] = improving_incumbents(
            check("incumbents", knapsack(False), reference=knapsack_ref(*LEFT_BEHIND)))
        results["incumbents_maximize"] = improving_incumbents(
            check("incumbents_maximize", knapsack(True), reference=knapsack_ref(*PACKED)), minimize=False)
        results["incumbent_values"] = incumbents_with_values(
            check("incumbent_values", knapsack(False), reference=knapsack_ref(*LEFT_BEHIND),
                  incumbent_values=True))

    try:
        image_identity({"id": SOLVER, "image": "dcp-eval/definitely-absent:readiness"})
        results["missing_image"] = False
    except EvaluationError as error:
        results["missing_image"] = error.reason == "infrastructure_error"

    print(json.dumps(results, sort_keys=True))
    if not all(results.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
