"""Readiness checks for the cpoptimizer_python integration and its current image.

Drives the repository evaluator against real containers, prints a JSON object
mapping check name to Boolean on stdout, and exits nonzero if any check failed.
`python -m generation.readiness check --solver cpoptimizer_python` runs this and
keeps its output as the readiness evidence.

The licence_missing check runs the solver with DCP_LICENCE_CPOPTIMIZER=none, so it
needs no licence: it passes when the Community Edition runs the model.
"""
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from evaluation import evaluate, improving_incumbents
from evaluation.execution import image_identity
from evaluation.results import EvaluationError

SOLVER = "cpoptimizer_python"

# The trusted reference is CPMpy, as in the other integrations' checks: it judges
# the same declared outputs independently of CP Optimizer.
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
solution = {"x": int(x.value()), "y": int(y.value())}
print(json.dumps(solution))
'''
OPTIMIZING = REFERENCE.replace("optimize = False", "optimize = True")
MAXIMIZING = OPTIMIZING.replace("model.minimize", "model.maximize")
# objective_values: every objective the runner reports is the problem's own value. A maximisation whose
# objective has a constant term (which a solver may drop, or negate with the objective) and a minimisation
# with a negative optimum; accepted means the runner reported exactly the reference's optimum, 7 and -5.
CONSTANT_MAXIMUM = OPTIMIZING.replace("model.minimize(x + y)", "model.maximize(3 + x + y)")
NEGATIVE_MINIMUM = OPTIMIZING.replace("model.minimize(x + y)", "model.minimize(x - y - 3)")

# A 15-item knapsack that CP Optimizer proves within the budget. A 40-item one with six-digit
# weights does not finish in 60 s: a property of the model, not a runner fault.
KNAPSACK_DATA = '''weights = [23, 31, 29, 44, 53, 38, 63, 85, 89, 82, 27, 41, 58, 19, 66]
values = [92, 57, 49, 68, 60, 43, 67, 84, 87, 72, 35, 52, 70, 25, 80]
capacity = 250
'''
KNAPSACK = f'''
# Data
{KNAPSACK_DATA}# End of data
import cpmpy as cp
import json
x = cp.boolvar(shape=len(weights), name="x")
model = cp.Model(cp.sum(x * weights) <= capacity)
model.maximize(cp.sum(x * values))
model.solve()
solution = {{"x": x.value().tolist()}}
print(json.dumps(solution))
'''

# Reference for a check whose instance carries fields the model does not read (ragged
# rows, a name, a note): the submission must bind only what it uses.
INSTANCE_SHAPES = """
# Data
n = 2
optimize = False
rows = [[1, 2], [3]]
name = "ragged"
note = "unused"
# End of data
import cpmpy as cp
import json
x = cp.intvar(0, n, name="x")
y = cp.intvar(0, n, name="y")
model = cp.Model(x + y == n)
model.solve()
solution = {"x": int(x.value()), "y": int(y.value())}
print(json.dumps(solution))
"""
# Reference shapes: a three-level integer array, a Boolean matrix and a value beyond 32 bits.
OUTPUT_SHAPES = """
# Data
# End of data
import cpmpy as cp
import json
cube = cp.intvar(0, 3, shape=(2, 2, 2), name="cube")
flags = cp.boolvar(shape=(2, 2), name="flags")
big = cp.intvar(2**40, 2**40 + 1, name="big")
model = cp.Model(cube[0, 0, 0] + 1 == 2, big == 2**40, cp.sum(flags) >= 0, cp.sum(cube) >= 0)
model.solve()
solution = {"cube": cube.value().tolist(),
            "flags": [[bool(v) for v in row] for row in flags.value().tolist()],
            "big": int(big.value())}
print(json.dumps(solution))
"""
# Reference for the wide sum: one declared total.
LARGE_TOTAL = """
# Data
# End of data
import cpmpy as cp
import json
total = cp.intvar(0, 3000, name="total")
bits = [cp.intvar(1, 1) for _ in range(3000)]
model = cp.Model(total == cp.sum(bits))
model.solve()
solution = {"total": int(total.value())}
print(json.dumps(solution))
"""
# A minimisation whose optimum is the lower bound plus one step.
STEP_ONE_REFERENCE = """
# Data
# End of data
import cpmpy as cp
import json
x = cp.intvar(1, 5, name="x")
model = cp.Model()
model.minimize(x)
model.solve()
solution = {"x": int(x.value())}
print(json.dumps(solution))
"""

HEADER0 = ("from docplex.cp.model import CpoModel\n"
           "from docplex.cp.expression import integer_var\n"
           "from docplex.cp.modeler import minimize, maximize\n\n\n"
           "def build(instance):\n    model = CpoModel()\n")
HEADER = ("from docplex.cp.model import CpoModel\n"
          "from docplex.cp.expression import integer_var\n"
          "from docplex.cp.modeler import minimize, maximize\n\n\n"
          "def build(instance):\n    n = instance['n']\n    model = CpoModel()\n")
BOUNDED = ("    x = integer_var(0, n, name='x')\n"
           "    y = integer_var(0, n, name='y')\n")
GOOD = HEADER + BOUNDED + ("    model.add(x + y == n)\n"
                           "    return model, {'x': x, 'y': y}\n")
OPTIMAL = HEADER + BOUNDED + ("    model.add(x + y >= n)\n"
                              "    model.add(SENSE(x + y))\n"
                              "    return model, {'x': x, 'y': y}\n")
# Integer outputs with no upper bound, so the no-good cannot lean on one.
UNBOUNDED = HEADER + ("    x = integer_var(0, 10**9, name='x')\n"
                      "    y = integer_var(0, 10**9, name='y')\n"
                      "    model.add(x + y == n)\n"
                      "    return model, {'x': x, 'y': y}\n")
# Outputs that are expressions rather than variables: the runner must say so, not
# guess a value for them.
EXPRESSION = HEADER + ("    x = integer_var(0, n, name='x')\n"
                       "    return model, {'x': x, 'y': n - x}\n")
KNAPSACK_MODEL = """from docplex.cp.model import CpoModel
from docplex.cp.expression import binary_var_list
from docplex.cp.modeler import maximize, sum as cp_sum


def build(instance):
    weights, values = instance["weights"], instance["values"]
    model = CpoModel()
    x = binary_var_list(len(weights), name="x")
    model.add(cp_sum(w * x[i] for i, w in enumerate(weights)) <= instance["capacity"])
    model.add(maximize(cp_sum(v * x[i] for i, v in enumerate(values))))
    return model, {"x": x}
"""
# The same knapsack as a minimisation of the value left out: an objective with a constant, whose improving
# solutions must be reported in the problem's terms (incumbents).
LEFT_OUT = KNAPSACK.replace("model.maximize(cp.sum(x * values))", "model.minimize(sum(values) - cp.sum(x * values))")
LEFT_OUT_MODEL = KNAPSACK_MODEL.replace(
    "from docplex.cp.modeler import maximize,", "from docplex.cp.modeler import minimize,").replace(
    "model.add(maximize(cp_sum(v * x[i] for i, v in enumerate(values))))",
    "model.add(minimize(sum(values) - cp_sum(v * x[i] for i, v in enumerate(values))))")
# The fixture's objective as 3 + x + y (maximised) and as x - y - 3 (minimised), for objective_values.
CONSTANT_OPTIMAL = OPTIMAL.replace("SENSE(x + y)", "maximize(3 + x + y)")
NEGATIVE_OPTIMAL = OPTIMAL.replace("SENSE(x + y)", "minimize(x - y - 3)")
# The submission writes to file descriptor 1 and to Python's stdout; neither may
# reach the protocol stream.
NOISY = HEADER.replace("    model = CpoModel()\n",
                       "    import os\n    os.write(1, b'noise on fd 1\\n')\n    print('noise')\n"
                       "    model = CpoModel()\n") + BOUNDED + (
    "    model.add(x + y == n)\n"
    "    return model, {'x': x, 'y': y}\n")
MALFORMED = "def build(instance):\n    return None, {}\n"
UNSATISFIABLE = HEADER + BOUNDED + ("    model.add(x >= n + 1)\n"
                                    "    return model, {'x': x, 'y': y}\n")
SLOW = "import time\n\n\ndef build(instance):\n    time.sleep(120)\n"
# Hard enough that CP Optimizer cannot prove the optimum in a few seconds: a
# subset-sum over 60 binaries with an objective that must be proven.
UNPROVEN = HEADER + BOUNDED + (
    "    import random\n"
    "    from docplex.cp.expression import binary_var_list\n"
    "    from docplex.cp.modeler import minimize, sum as cp_sum\n"
    "    random.seed(1)\n"
    "    rows = [[random.randint(0, 99) for _ in range(60)] for _ in range(6)]\n"
    "    picks = binary_var_list(60)\n"
    "    slack = [integer_var(0, 10**6) for _ in range(12)]\n"
    "    for r, row in enumerate(rows):\n"
    "        model.add(cp_sum(a * picks[j] for j, a in enumerate(row))"
    " + slack[2 * r] - slack[2 * r + 1] == sum(row) // 2)\n"
    "    model.add(x + y == n)\n"
    "    model.add(minimize(cp_sum(slack)))\n"
    "    return model, {'x': x, 'y': y}\n")
# The no-good must cover declared outputs only: a free auxiliary variable.
AUXILIARY = HEADER + BOUNDED + ("    aux = integer_var(0, 1, name='aux')\n"
                                "    model.add(x + y == n)\n"
                                "    model.add(aux >= 0)\n"
                                "    return model, {'x': x, 'y': y}\n")
# Outputs of three levels, a Boolean matrix and a value beyond 32 bits, all named.
SHAPES = HEADER0 + ("    from docplex.cp.expression import binary_var\n"
                   "    cube = [[[integer_var(0, 3, name=f'c{i}{j}{k}') for k in range(2)]"
                   " for j in range(2)] for i in range(2)]\n"
                   "    flags = [[binary_var(name=f'f{i}{j}') for j in range(2)] for i in range(2)]\n"
                   "    big = integer_var(2**40, 2**40 + 1, name='big')\n"
                   "    model.add(cube[0][0][0] + 1 == 2)\n"
                   "    model.add(big == 2**40)\n"
                   "    model.add(sum(f for row in flags for f in row) >= 0)\n"
                   "    model.add(sum(c for plane in cube for row in plane for c in row) >= 0)\n"
                   "    return model, {'cube': cube, 'flags': flags, 'big': big}\n")
# An error from the solver's own library, which must come back with its message.
# A declared output that no constraint mentions, with a one-value domain: CP Optimizer leaves such a
# variable out of its solution unless the runner keeps it in the model.
UNCONSTRAINED = HEADER + ("    x = integer_var(n, n, name='x')\n"
                          "    y = integer_var(0, n, name='y')\n"
                          "    model.add(y == 0)\n"
                          "    return model, {'x': x, 'y': y}\n")
RAISES = HEADER + BOUNDED + ("    model.add(x + 1)\n"
                             "    return model, {'x': x, 'y': y}\n")
STEP_ONE = ("from docplex.cp.model import CpoModel\n"
            "from docplex.cp.expression import integer_var\n"
            "from docplex.cp.modeler import minimize\n\n\n"
            "def build(instance):\n    model = CpoModel()\n"
            "    x = integer_var(1, 5, name='x')\n"
            "    model.add(minimize(x))\n"
            "    return model, {'x': x}\n")
# A sum over 3000 variables used as an output. Each term is fixed to one value: the
# Community Edition refuses a search space above 2^1000, which free Booleans would exceed.
LARGE = HEADER0 + ("    from docplex.cp.expression import integer_var as var\n"
                  "    from docplex.cp.modeler import sum as cp_sum\n"
                  "    bits = [var(1, 1) for _ in range(3000)]\n"
                  "    total = integer_var(0, 3000, name='total')\n"
                  "    model.add(total == cp_sum(bits))\n"
                  "    return model, {'total': total}\n")
ISOLATED = HEADER + ("    import os, socket\n"
                     "    assert os.getuid() != 0, 'container runs as root'\n"
                     "    assert sorted(os.listdir('/input')) == ['model.py', 'request.json'], 'unexpected /input'\n"
                     "    assert not os.path.exists('/dataset'), 'dataset is visible to the candidate'\n"
                     "    probe = socket.socket()\n"
                     "    probe.settimeout(0.5)\n"
                     "    assert probe.connect_ex(('1.1.1.1', 443)) != 0, 'network reachable'\n") + BOUNDED + (
    "    model.add(x + y == n)\n"
    "    return model, {'x': x, 'y': y}\n")


def sensed(source, sense):
    """OPTIMAL with its direction spelled out: minimize or maximize of x + y."""
    return source.replace("SENSE", sense)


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

        def exhausts(name, result, count):
            first = result["instances"][0] if result["instances"] else {}
            results[name] = (results[name] and first.get("solutions_received") == count
                             and first.get("runner_status", {}).get("status") == "complete")

        check("satisfaction", GOOD)
        check("changed_instances", GOOD, instances=[{"n": 3, "optimize": False}], instance_count=2)
        check("enumeration", GOOD, solution_limit=3)
        # x+y==2 has exactly three solutions, so asking for more must come back as exhaustion.
        exhausts("exhausted_enumeration", check("exhausted_enumeration", GOOD, solution_limit=5), 3)
        exhausts("unbounded_enumeration", check("unbounded_enumeration", UNBOUNDED, solution_limit=5), 3)
        check("minimization", sensed(OPTIMAL, "minimize"), reference=OPTIMIZING)
        check("maximization", sensed(OPTIMAL, "maximize"), reference=MAXIMIZING)
        results["objective_values"] = all(
            check("objective_values", source, reference=reference)["accepted"]
            for source, reference in ((CONSTANT_OPTIMAL, CONSTANT_MAXIMUM), (NEGATIVE_OPTIMAL, NEGATIVE_MINIMUM)))
        # Three optima; enumeration past them must stay at the optimum and then stop.
        exhausts("optimum_enumeration", check("optimum_enumeration", sensed(OPTIMAL, "minimize"),
                                              reference=OPTIMIZING, solution_limit=5), 3)
        check("proven_optimum", KNAPSACK_MODEL, reference=KNAPSACK)
        # The solution callback reports the knapsack's improving solutions, which end at the proven optimum; as a
        # minimisation of the value left out, with its constant, too.
        results["incumbents"] = improving_incumbents(
            check("incumbents", LEFT_OUT_MODEL, reference=LEFT_OUT))
        results["incumbents_maximize"] = improving_incumbents(
            check("incumbents_maximize", KNAPSACK_MODEL, reference=KNAPSACK), minimize=False)
        # The runner never bounds the objective itself: the solver proves the optimum, so a
        # minimisation with a one-unit step to its optimum must still come back exact.
        check("minimization_step_one", STEP_ONE, reference=STEP_ONE_REFERENCE)
        check("auxiliary_free_distinct", AUXILIARY, solution_limit=3)
        check("output_shapes", SHAPES, reference=OUTPUT_SHAPES)
        check("unconstrained_output", UNCONSTRAINED, solution_limit=1)
        check("instance_shapes", GOOD, reference=INSTANCE_SHAPES)
        check("expression_output", EXPRESSION, expected={"execution_error", "invalid_output", "unsupported"})
        check("error_detail", RAISES, expected={"execution_error"})
        check("large_model", LARGE, reference=LARGE_TOTAL)
        check("stray_stdout", NOISY)
        check("isolation", ISOLATED)
        check("malformed_output", MALFORMED, expected={"execution_error", "invalid_output"})
        check("empty_output", UNSATISFIABLE, expected={"no_solution"})
        # An unproven optimum must come back as a timeout with no solution at all.
        unproven = check("optimization_timeout", UNPROVEN, expected={"execution_timeout"}, execution_timeout=5)
        first = unproven["instances"][0] if unproven.get("instances") else {}
        results["optimization_timeout"] = results["optimization_timeout"] and first.get("solutions_received", 0) == 0
        check("timeout_cleanup", SLOW, expected={"execution_timeout"}, execution_timeout=2)

        # The solver with no licence bound: the Community Edition runs the model.
        with patch.dict(os.environ, {"DCP_LICENCE_CPOPTIMIZER": "none"}):
            unlicensed = check("licence_missing", GOOD)
        results["licence_missing"] = results["licence_missing"] and unlicensed.get("licence") == "size-limited"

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
