"""Readiness checks for the yices_python integration and its current image.

Drives the repository evaluator against real containers, prints a JSON object
mapping check name to Boolean on stdout, and exits nonzero if any check failed.
`python -m generation.readiness check --solver yices_python` runs this and keeps
its output as the readiness evidence.
"""
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from evaluation import evaluate
from evaluation.execution import image_identity
from evaluation.results import EvaluationError

SOLVER = "yices_python"

# Trusted references, kept here so this script does not depend on the test
# suite. n=2 gives x+y==2 exactly three solutions.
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

PRE = ("from yices import Config, Context, Terms, Types\n"
       "I = Terms.integer\n"
       "def iv(name):\n"
       "    return Terms.new_uninterpreted_term(Types.int_type(), name)\n"
       "def bv(name):\n"
       "    return Terms.new_uninterpreted_term(Types.bool_type(), name)\n"
       "def ge(a, b): return Terms.arith_geq_atom(a, b)\n"
       "def le(a, b): return Terms.arith_leq_atom(a, b)\n"
       "def eq(a, b): return Terms.arith_eq_atom(a, b)\n"
       "def box(v, lo, hi): return [ge(v, I(lo)), le(v, I(hi))]\n"
       "def ctx(formulas, logic=None):\n"
       "    if logic is None:\n"
       "        context = Context()\n"
       "    else:\n"
       "        config = Config()\n"
       "        config.default_config_for_logic(logic)\n"
       "        context = Context(config)\n"
       "    context.assert_formulas(formulas)\n"
       "    return context\n")


def sub(body):
    return PRE + body


GOOD = sub("def create_model(instance):\n"
           "    n = instance['n']\n"
           "    x, y = iv('x'), iv('y')\n"
           "    f = box(x, 0, n) + box(y, 0, n) + [eq(Terms.add(x, y), I(n))]\n"
           "    return ctx(f), {'x': x, 'y': y}\n")
# unsupported_optimization: this integration takes no objective, so a satisfaction model of
# an optimisation problem must be rejected when its answer is not optimal (x + y is n + 1,
# the optimum n), and a model that returns an objective must be refused.
NOT_OPTIMAL = GOOD.replace("box(y, 0, n) + [eq(Terms.add(x, y), I(n))]",
                           "box(y, 0, n + 1) + [eq(Terms.add(x, y), I(n + 1))]")
WITH_OBJECTIVE = GOOD.replace("[eq(Terms.add(x, y), I(n))]", "[ge(Terms.add(x, y), I(n))]").replace(
    "return ctx(f), {'x': x, 'y': y}", "return ctx(f), {'x': x, 'y': y}, ('minimize', Terms.add(x, y))")
# The form models retained before 2026-12-09 use: build(instance) -> (formulas, outputs).
LEGACY = sub("def build(instance):\n"
             "    n = instance['n']\n"
             "    x, y = iv('x'), iv('y')\n"
             "    return box(x, 0, n) + box(y, 0, n) + [eq(Terms.add(x, y), I(n))], {'x': x, 'y': y}\n")
MALFORMED = "def create_model(instance):\n    return None, {}\n"
UNSATISFIABLE = sub("def create_model(instance):\n"
                    "    x = iv('x')\n"
                    "    return ctx([Terms.false()]), {'x': x, 'y': I(2)}\n")
SLOW = "import time\ndef create_model(instance):\n    time.sleep(120)\n"
ISOLATED = ("import os, socket\n" + PRE +
            "def create_model(instance):\n"
            "    assert os.getuid() != 0, 'container runs as root'\n"
            "    assert sorted(os.listdir('/input')) == ['model.py', 'request.json'], 'unexpected /input'\n"
            "    assert not os.path.exists('/dataset'), 'dataset is visible to the candidate'\n"
            "    probe = socket.socket()\n"
            "    probe.settimeout(0.5)\n"
            "    assert probe.connect_ex(('1.1.1.1', 443)) != 0, 'network reachable'\n"
            "    n = instance['n']\n"
            "    x, y = iv('x'), iv('y')\n"
            "    f = box(x, 0, n) + box(y, 0, n) + [eq(Terms.add(x, y), I(n))]\n"
            "    return ctx(f), {'x': x, 'y': y}\n")
# standalone_block: a run block at the end that would fail if the runner executed it
# (it reads a file named on the command line).
STANDALONE = GOOD + (
    "\n\nif __name__ == '__main__':\n"
    "    import json\n"
    "    import sys\n"
    "    instances = json.load(open(sys.argv[1]))\n"
    "    context, outputs = create_model(instances[0])\n"
    "    print(outputs)\n")

# Bug-class checks (readiness_level 2). Each one is accepted only when the runner
# does what the contract says; see CONTRACT.md.
NESTED_REFERENCE = '''
import cpmpy as cp
import json
x = cp.intvar(0, 2, name="x")
y = cp.intvar(0, 2, name="y")
model = cp.Model(x + y == 2)
model.solve()
solution = {"m": [[[int(x.value())], [int(y.value())]], [[int(y.value())], [int(x.value())]]],
            "v": [int(x.value()), int(y.value())], "w": 2 ** 40 + int(x.value())}
print(json.dumps(solution))
'''
NESTED_SUBMISSION = sub("def create_model(instance):\n"
                        "    x, y = iv('x'), iv('y')\n"
                        "    f = box(x, 0, 2) + box(y, 0, 2) + [eq(Terms.add(x, y), I(2))]\n"
                        "    w = Terms.add(x, I(2 ** 40))\n"
                        "    return ctx(f), {'m': [[[x], [y]], [[y], [x]]], 'v': [x, y], 'w': w}\n")
BOOL_REFERENCE = '''
import cpmpy as cp
import json
x = cp.intvar(0, 2, name="x")
model = cp.Model(x >= 1)
model.solve()
solution = {"x": int(x.value()), "b": bool(x.value() >= 1), "c": True}
print(json.dumps(solution))
'''
BOOL_SUBMISSION = sub("def create_model(instance):\n"
                      "    x, b = iv('x'), bv('b')\n"
                      "    f = box(x, 1, 2) + [Terms.eq(b, ge(x, I(1)))]\n"
                      "    return ctx(f), {'x': x, 'b': b, 'c': True}\n")
STDOUT_SUBMISSION = ("print('model noise on stdout')\n" + GOOD.replace(
    "    return ctx(f),", "    print('more noise')\n    Terms.print_to_fd(1, f[0], 80, 1, 0)\n    return ctx(f),"))
AUX_SUBMISSION = sub("def create_model(instance):\n"
                     "    x, y, a = iv('x'), iv('y'), iv('a')\n"
                     "    f = box(x, 0, 2) + box(y, 0, 2) + box(a, 0, 2) + [eq(Terms.add(x, y), I(2))]\n"
                     "    return ctx(f), {'x': x, 'y': y}\n")
LARGE_REFERENCE = '''
import cpmpy as cp
import json
bs = cp.boolvar(shape=3000, name="b")
model = cp.Model(cp.sum(bs) == 1500)
model.solve()
solution = {"total": 1500}
print(json.dumps(solution))
'''
LARGE_SUBMISSION = sub("def create_model(instance):\n"
                       "    bs = [bv('b%d' % i) for i in range(3000)]\n"
                       "    total = Terms.sum([Terms.ite(b, I(1), I(0)) for b in bs])\n"
                       "    return ctx([eq(total, I(1500))]), {'total': total}\n")
# x * y is nonlinear: the default context refuses it; a QF_NIA context (MCSAT) takes it.
# The runner checks the returned context as it is, so the context's logic is the model's.
NONLINEAR = sub("def create_model(instance):\n"
                "    n = instance['n']\n"
                "    x, y = iv('x'), iv('y')\n"
                "    f = box(x, 0, n) + box(y, 0, n) + [eq(Terms.add(x, y), I(n)), ge(Terms.mul(x, y), I(0))]\n"
                "    return ctx(f, LOGIC_VALUE), {'x': x, 'y': y}\n")
# The retained form selects its logic with a module-level LOGIC.
LEGACY_NONLINEAR = sub("LOGIC = 'QF_NIA'\n"
                       "def build(instance):\n"
                       "    n = instance['n']\n"
                       "    x, y = iv('x'), iv('y')\n"
                       "    f = box(x, 0, n) + box(y, 0, n) + [eq(Terms.add(x, y), I(n)), ge(Terms.mul(x, y), I(0))]\n"
                       "    return f, {'x': x, 'y': y}\n")
# A Python comparison is a bool, not a term: in the retained form the runner must say so.
PYTHON_BOOL = sub("def build(instance):\n"
                  "    x = iv('x')\n"
                  "    return box(x, 0, 2) + [x > 1], {'x': x}\n")
# 14 pigeons in 13 holes: unsat but far beyond 2 s.
PIGEONHOLE = sub("def create_model(instance):\n"
                 "    xs = [iv('p%d' % i) for i in range(14)]\n"
                 "    f = [c for x in xs for c in box(x, 0, 12)]\n"
                 "    f += [Terms.distinct(xs)]\n"
                 "    return ctx(f), {'p0': xs[0]}\n")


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
        # instance_shapes: extra keys, a string and ragged data are ignored by the
        # submission (it reads only `n`), on two instances of different shapes.
        check("instance_shapes", GOOD,
              instances=[{"n": 2, "optimize": False, "name": "a", "note": "b", "label": "s",
                          "ragged": [[1], [2, 3]]},
                         {"n": 3, "optimize": False, "name": "c", "note": "d", "label": "t",
                          "ragged": [[4, 5, 6]]}],
              instance_count=2)
        check("enumeration", GOOD, solution_limit=3)
        check("unsupported_optimization", NOT_OPTIMAL, reference=OPTIMIZING,
              expected={"suboptimal_solution", "invalid_solution", "wrong_solution"})
        refused = check("objective_refused", WITH_OBJECTIVE, reference=OPTIMIZING,
                        expected={"execution_error"})
        results["objective_refused"] = (results["objective_refused"]
                                        and "satisfaction-only" in json.dumps(refused))
        check("legacy_build", LEGACY, solution_limit=3)
        check("isolation", ISOLATED)
        check("malformed_output", MALFORMED, expected={"execution_error", "invalid_output"})
        check("empty_output", UNSATISFIABLE, expected={"no_solution"})
        check("timeout_cleanup", SLOW, expected={"execution_timeout"}, execution_timeout=2)
        check("standalone_block", STANDALONE)

        # timeout_classification: a hard unsat instance still times out, never errors
        check("timeout_classification", PIGEONHOLE, expected={"execution_timeout"},
              execution_timeout=2, reference=REFERENCE)
        check("output_shapes", NESTED_SUBMISSION, reference=NESTED_REFERENCE)
        check("bool_leaves", BOOL_SUBMISSION, reference=BOOL_REFERENCE)
        check("auxiliary_free_distinct", AUX_SUBMISSION, solution_limit=3)
        check("stray_stdout", STDOUT_SUBMISSION, reference=REFERENCE)
        check("large_model", LARGE_SUBMISSION, reference=LARGE_REFERENCE, execution_timeout=120)
        # The returned context's logic is kept: the default context refuses a product of
        # two unknowns with Yices's own message, a QF_NIA context enumerates it.
        error = check("error_detail", NONLINEAR.replace("LOGIC_VALUE", "None"),
                      expected={"execution_error"})
        results["error_detail"] = (results["error_detail"]
                                   and "does not support non-linear arithmetic" in json.dumps(error))
        check("logic_honoured", NONLINEAR.replace("LOGIC_VALUE", "'QF_NIA'"), solution_limit=3)
        check("legacy_logic", LEGACY_NONLINEAR, solution_limit=3)
        python_bool = check("python_bool_formula", PYTHON_BOOL, expected={"execution_error"})
        results["python_bool_formula"] = (results["python_bool_formula"]
                                          and "not a Boolean Yices term" in json.dumps(python_bool))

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
