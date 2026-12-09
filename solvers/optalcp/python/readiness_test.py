"""Readiness checks for the optalcp_python integration and its current image.

Drives the repository evaluator against real containers, prints a JSON object
mapping check name to Boolean on stdout, and exits nonzero if any check failed.
`python -m generation.readiness check --solver optalcp_python` runs this and keeps its
output as the readiness evidence.

The solver is a licensed install that the evaluator binds at run time. Without it on this
machine, every check that solves fails with `licence_unavailable`; `licence_missing`
(DCP_LICENCE_OPTALCP=none) is the check that needs no licence: it proves the solver's
absence is reported as a licence failure, not as a fault in the model.
"""
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from evaluation import evaluate
from evaluation.execution import image_identity
from evaluation.results import EvaluationError

SOLVER = "optalcp_python"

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

GOOD = ("import optalcp as cp\n"
        "def create_model(instance):\n"
        "    n = instance['n']\n"
        "    model = cp.Model()\n"
        "    x, y = model.int_var(0, n, name='x'), model.int_var(0, n, name='y')\n"
        "    model.enforce(x + y == n)\n"
        "    return model, {'x': x, 'y': y}\n")
OPTIMAL = ("import optalcp as cp\n"
           "def create_model(instance):\n"
           "    n = instance['n']\n"
           "    model = cp.Model()\n"
           "    x, y = model.int_var(0, n, name='x'), model.int_var(0, n, name='y')\n"
           "    model.enforce(x + y >= n)\n"
           "    model.OBJECTIVE(x + y)\n"
           "    return model, {'x': x, 'y': y}\n")
MALFORMED = "def create_model(instance):\n    return None, {}\n"
UNSATISFIABLE = ("import optalcp as cp\n"
                 "def create_model(instance):\n"
                 "    model = cp.Model()\n"
                 "    x = model.int_var(0, 1, name='x')\n"
                 "    model.enforce(x == 0)\n"
                 "    model.enforce(x == 1)\n"
                 "    return model, {'x': x, 'y': 2}\n")
SLOW = "import time\ndef create_model(instance):\n    time.sleep(120)\n"
ISOLATED = ("import os, socket\n"
            "import optalcp as cp\n"
            "def create_model(instance):\n"
            "    assert os.getuid() != 0, 'container runs as root'\n"
            "    assert sorted(os.listdir('/input')) == ['model.py', 'request.json'], 'unexpected /input'\n"
            "    assert not os.path.exists('/dataset'), 'dataset is visible to the candidate'\n"
            "    probe = socket.socket()\n"
            "    probe.settimeout(0.5)\n"
            "    assert probe.connect_ex(('1.1.1.1', 443)) != 0, 'network reachable'\n"
            "    try:\n"
            "        open('/input/written', 'w')\n"
            "        raise AssertionError('input is writable')\n"
            "    except OSError:\n"
            "        pass\n"
            "    n = instance['n']\n"
            "    model = cp.Model()\n"
            "    x, y = model.int_var(0, n, name='x'), model.int_var(0, n, name='y')\n"
            "    model.enforce(x + y == n)\n"
            "    return model, {'x': x, 'y': y}\n")

# standalone_block: the entrypoint named create_model, and a standalone run block at the
# end that would fail if the runner executed it (it reads a file named on the command line).
STANDALONE = GOOD + (
    "\n\nif __name__ == '__main__':\n"
    "    import json\n"
    "    import sys\n"
    "    instances = json.load(open(sys.argv[1]))\n"
    "    model, outputs = create_model(instances[0])\n"
    "    print(outputs)\n")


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
        check("enumeration", GOOD, solution_limit=3)
        check("minimization", OPTIMAL.replace("OBJECTIVE", "minimize"), reference=OPTIMIZING)
        check("maximization", OPTIMAL.replace("OBJECTIVE", "maximize"), reference=MAXIMIZING)
        # Several optimal solutions: the runner pins the proven optimum, then enumerates under it.
        check("optimal_enumeration", OPTIMAL.replace("OBJECTIVE", "minimize"), reference=OPTIMIZING, solution_limit=2)
        check("isolation", ISOLATED)
        check("malformed_output", MALFORMED, expected={"execution_error", "invalid_output"})
        check("empty_output", UNSATISFIABLE, expected={"no_solution"})
        check("timeout_cleanup", SLOW, expected={"execution_timeout"}, execution_timeout=2)
        check("standalone_block", STANDALONE)
        with patch.dict(os.environ, {"DCP_LICENCE_OPTALCP": "none"}):
            check("licence_missing", GOOD, expected={"licence_unavailable"})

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
