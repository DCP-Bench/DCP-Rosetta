"""Readiness checks for the parasol_minizinc integration and its current image.

Drives the repository evaluator against real containers, prints a JSON object
mapping check name to Boolean on stdout, and exits nonzero if any check failed.
`python -m generation.readiness check --solver parasol_minizinc` runs this and
keeps its output as the readiness evidence.

Every instance field is bound as a model parameter, so each candidate below
declares `n` and `optimize` even where it only uses one of them.

Parasol-e cannot enumerate, so `unsupported_enumeration` takes the place of the
enumeration checks, and every optimisation here is checked at one solution.

`ragged_field`, `mixed_type_rows` and `unbindable_field_refused` cover the
reshaping run.py applies to fields MiniZinc's data interface cannot take as
they are: padded ragged rows with `<field>_len`, one array per column of
mixed-type rows, and a clear refusal for a shape neither rule covers.

The isolation check differs from the Python integrations by necessity. MiniZinc
is declarative and cannot inspect its own container, so that check drives the
image directly under the evaluator's own container flags instead of through a
submission. It tests the same guarantees on the same image; it just cannot route
them through the MiniZinc entrypoint.

`licence_missing` runs the portfolio without a Gurobi licence: the evaluator binds
none, Gurobi's member of the portfolio fails to start, and the others answer.
"""
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from evaluation import evaluate, improving_incumbents
from evaluation.execution import image_identity, integration, run_process
from evaluation.results import EvaluationError

SOLVER = "parasol_minizinc"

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

OUTPUT = r'output ["{\"x\":", show(x), ",\"y\":", show(y), "}"];' + "\n"
HEAD = "int: n;\nbool: optimize;\nvar 0..n: x;\nvar 0..n: y;\n"

GOOD = HEAD + "constraint if optimize then x+y >= n else x+y = n endif;\nsolve satisfy;\n" + OUTPUT
# The integration convention for optimization: a named integer `objective` and
# an unannotated solve item on its own line.
OPTIMAL = (HEAD + "constraint x+y >= n;\nvar int: objective = x+y;\nsolve DIRECTION objective;\n" + OUTPUT)
# Compiles and solves, but its output is not the JSON object the runner parses.
MALFORMED = HEAD + "constraint x+y = n;\nsolve satisfy;\noutput [\"not json\"];\n"
UNSATISFIABLE = HEAD + "constraint x+y = n;\nconstraint x = n;\nconstraint y = n;\nsolve satisfy;\n" + OUTPUT

# optimization_timeout: the reference is easy (minimise x, optimum n); the submission adds an unrelated Golomb
# ruler to its objective, so the portfolio finds a solution at once but cannot prove the optimum within the
# budget. A correct runner emits no solution (incumbents are not solutions); one that leaks its unproven
# result fails the check whatever the reference says. The same model, run longer, is the timeout_cleanup check.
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
UNPROVABLE = ('include "globals.mzn";\nint: n;\nvar 0..10: x;\narray[1..12] of var 0..400: marks;\n'
              "constraint x >= n;\nconstraint marks[1] = 0;\n"
              "constraint forall(i in 1..11)(marks[i] < marks[i+1]);\n"
              "constraint alldifferent([marks[j] - marks[i] | i in 1..11, j in i+1..12]);\n"
              "var int: objective = 1000 * x + marks[12];\nsolve minimize objective;\n"
              r'output ["{\"x\":", show(x), "}"];' + "\n")
# minimization_step_one: the optimum sits one below an easy solution.
STEP_REF = EASY_MIN.replace("x >= n", "x >= n - 1")
STEP = ("int: n;\nvar 0..10: x;\nconstraint x >= n - 1;\nvar int: objective = x;\nsolve minimize objective;\n"
        r'output ["{\"x\":", show(x), "}"];' + "\n")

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
SHAPES = ("int: n;\narray[1..2, 1..2, 1..2] of var 0..10: cube;\narray[1..2, 1..2] of var bool: grid;\n"
          "var 0..40000000000: big;\n"
          "constraint forall(i, j, k in 1..2)(cube[i, j, k] = (i - 1) + (j - 1) + (k - 1) + n);\n"
          "constraint forall(i, j in 1..2)(grid[i, j] = (i = j));\n"
          "constraint big = 30000000000 + n;\nsolve satisfy;\n"
          r'output ["{\"cube\":", showJSON(cube), ",\"grid\":", showJSON(grid), ",\"big\":", show(big), "}"];' + "\n")

# instance_shapes: ragged rows, rows of mixed types, a string field the model ignores, and name/note keys, on
# two instances with different shapes.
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
SHAPED = ("int: n;\narray[int, int] of int: rows;\narray[int] of int: rows_len;\narray[int] of int: mixed_1;\n"
          "var 0..1000: total;\nvar 0..1000: key;\n"
          "constraint total = n + sum(i in index_set(rows_len), j in 1..rows_len[i])(rows[i, j]);\n"
          "constraint key = sum(mixed_1);\nsolve satisfy;\n"
          r'output ["{\"total\":", show(total), ",\"key\":", show(key), "}"];' + "\n")
# error_detail: the model fails to compile; the evaluator must report execution_error with MiniZinc's own
# message, not a timeout or a bare exit code.
FAILING = HEAD + "constraint x + y = no_such_name;\nsolve satisfy;\n" + OUTPUT
# stray_stdout: the model prints to both streams while it compiles, in every compilation of it; the protocol
# stream must survive.
CHATTY = (HEAD + 'constraint trace_stdout("noise on stdout\\n");\nconstraint trace("noise on stderr\\n");\n'
          "constraint x + y = n;\nsolve satisfy;\n" + OUTPUT)
# large_model: 3000 Booleans in one sum, reported as an output.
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
LARGE = ("int: n;\narray[1..3000] of var bool: b;\nvar 0..3000: count;\n"
         "constraint count = sum(i in 1..3000)(bool2int(b[i]));\nconstraint count = n;\nsolve satisfy;\n"
         r'output ["{\"b\":", show(b), ",\"count\":", show(count), "}"];' + "\n")

# objective_values: every reported objective is the problem's own value. A maximisation whose objective has a
# constant term, and a minimisation with a negative optimum.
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
OBJECTIVE_MAX = ("int: n;\nvar 0..n: x;\nvar 0..n: y;\nconstraint x + y <= n;\n"
                 "var int: objective = 3 + x + y;\nsolve maximize objective;\n" + OUTPUT)
OBJECTIVE_MIN = OBJECTIVE_MAX.replace("x + y <= n", "x + y >= 1").replace(
    "3 + x + y;\nsolve maximize", "x - 2 * y - 4;\nsolve minimize")

# incumbents: the portfolio's improving solutions, in the problem's terms: a knapsack, maximised, and the same
# knapsack as a minimisation of the value left out (an objective with a constant), each ending at the optimum.
KNAPSACK_REF = """
# Data
weights = [12, 7, 11, 8, 9, 6, 5, 14, 10, 4, 13, 3]
values = [24, 13, 23, 15, 16, 11, 9, 28, 19, 7, 25, 5]
capacity = 40
# End of data
import cpmpy as cp
import json
x = cp.boolvar(shape=len(weights), name="x")
model = cp.Model(cp.sum(x * weights) <= capacity)
model.maximize(cp.sum(x * values))
model.solve()
solution = {"x": [int(v) for v in x.value()]}
print(json.dumps(solution))
"""
LEFT_OUT_REF = KNAPSACK_REF.replace("model.maximize(cp.sum(x * values))", "model.minimize(sum(values) - cp.sum(x * values))")
KNAPSACK = ("int: capacity;\narray[int] of int: weights;\narray[int] of int: values;\n"
            "array[index_set(weights)] of var bool: x;\n"
            "constraint sum(i in index_set(weights))(weights[i] * x[i]) <= capacity;\n"
            "var int: objective = sum(i in index_set(values))(values[i] * x[i]);\nsolve maximize objective;\n"
            r'output ["{\"x\":", show(x), "}"];' + "\n").replace("* x[i]", "* bool2int(x[i])")
LEFT_OUT = KNAPSACK.replace("var int: objective = sum(i in index_set(values))(values[i] * bool2int(x[i]));\nsolve maximize",
                            "var int: objective = sum(values) - sum(i in index_set(values))(values[i] * bool2int(x[i]));\n"
                            "solve minimize")

# The binding run.py adds for fields MiniZinc's data interface cannot take as
# they are. A ragged list of rows binds padded, with `<field>_len` beside it;
# the last instance is rectangular, where `<field>_len` is bound all the same.
RAGGED_REFERENCE = """
# Data
rows = [[1, 2], [3]]
# End of data
import cpmpy as cp
import json
total = cp.intvar(0, 100, shape=len(rows), name="total")
last = cp.intvar(0, 100, shape=len(rows), name="last")
model = cp.Model([total[i] == sum(row) for i, row in enumerate(rows)],
                 [last[i] == row[-1] for i, row in enumerate(rows)])
model.solve()
solution = {"total": total.value(), "last": last.value()}
print(json.dumps(solution))
"""
RAGGED = ("array[int,int] of int: rows;\narray[int] of int: rows_len;\n"
          "set of int: R = index_set(rows_len);\n"
          "array[R] of var 0..100: total;\narray[R] of var 0..100: last;\n"
          "constraint forall(i in R)(total[i] = sum(j in 1..rows_len[i])(rows[i,j]));\n"
          "constraint forall(i in R)(last[i] = rows[i, rows_len[i]]);\n"
          "solve satisfy;\n"
          r'output ["{\"total\":", show(total), ",\"last\":", show(last), "}"];' + "\n")
RAGGED_INSTANCES = [{"rows": [[4], [5, 6, 7], [8]]}, {"rows": [[1, 2], [3, 4]]}]

# Rows of one length whose columns differ in type bind as one array per
# column; here the third column is itself ragged, so it binds padded too.
MIXED_REFERENCE = """
# Data
items = [["a", 3, [[1, 2]]], ["b", 5, [[2, 2], [3, 1]]]]
# End of data
import cpmpy as cp
import json
score = cp.intvar(0, 1000, shape=len(items), name="score")
named = cp.boolvar(shape=len(items), name="named")
model = cp.Model([score[i] == value + sum(r * c for r, c in cells)
                  for i, (title, value, cells) in enumerate(items)],
                 [named[i] == (title == "b") for i, (title, value, cells) in enumerate(items)])
model.solve()
solution = {"score": score.value(), "named": named.value()}
print(json.dumps(solution))
"""
MIXED = ("array[int] of string: items_1;\narray[int] of int: items_2;\n"
         "array[int,int,int] of int: items_3;\narray[int] of int: items_3_len;\n"
         "set of int: I = index_set(items_2);\n"
         "array[I] of var 0..1000: score;\narray[I] of var bool: named;\n"
         "constraint forall(i in I)(score[i] = items_2[i]"
         " + sum(k in 1..items_3_len[i])(items_3[i,k,1] * items_3[i,k,2]));\n"
         "constraint forall(i in I)(named[i] <-> items_1[i] = \"b\");\n"
         "solve satisfy;\n"
         r'output ["{\"score\":", show(score), ",\"named\":", show(named), "}"];' + "\n")
MIXED_INSTANCES = [{"items": [["b", 1, [[3, 3]]], ["c", 0, [[1, 1], [2, 1], [1, 4]]], ["a", 2, []]]}]

# A row that is ragged and mixes types at once fits neither rule; the runner
# refuses it rather than guessing a layout.
REFUSED_REFERENCE = """
# Data
rows = [[1, 2], [3, [4]]]
# End of data
import cpmpy as cp
import json
total = cp.intvar(0, 100, shape=len(rows), name="total")
last = cp.intvar(0, 100, shape=len(rows), name="last")
model = cp.Model([total[i] == len(row) for i, row in enumerate(rows)],
                 [last[i] == len(row) for i, row in enumerate(rows)])
model.solve()
solution = {"total": total.value(), "last": last.value()}
print(json.dumps(solution))
"""

ISOLATION_PROBE = """import os, socket
probe = socket.socket(); probe.settimeout(0.5)
assert os.getuid() != 0, "container runs as root"
assert sorted(os.listdir("/input")) == ["model.mzn", "request.json"], "unexpected /input"
assert not os.path.exists("/dataset"), "dataset is visible to the candidate"
assert probe.connect_ex(("1.1.1.1", 443)) != 0, "network reachable"
try:
    open("/input/written", "w"); raise AssertionError("input is writable")
except OSError:
    pass
print("isolated")
"""


def isolation(temp):
    """Drive the image under the evaluator's container flags, without a submission."""
    staging = temp / "isolation"
    staging.mkdir()
    (staging / "model.mzn").write_text("solve satisfy;\n", encoding="utf-8")
    (staging / "request.json").write_text("{}", encoding="utf-8")
    staging.chmod(0o755)
    for path in staging.iterdir():
        path.chmod(0o644)
    code, out, err = run_process([
        "docker", "run", "--rm", "--pull=never", "--network=none", "--read-only",
        "--user=65534:65534", "--cap-drop=ALL", "--security-opt=no-new-privileges",
        "--pids-limit=128", "--log-driver=none", "--memory", "2048m", "--memory-swap", "2048m",
        "--cpus", "1", "--tmpfs", "/tmp:rw,exec,nosuid,size=536870912,mode=1777",
        "--mount", f"type=bind,source={staging},target=/input,readonly",
        "--workdir=/tmp", "--env=HOME=/tmp", "--entrypoint", "python",
        integration(SOLVER)["image"], "-c", ISOLATION_PROBE], 120)
    if code:
        print(err[-400:], file=sys.stderr)
    return code == 0 and "isolated" in out


def main():
    results = {}
    with tempfile.TemporaryDirectory(prefix="dcp_readiness_") as directory:
        temp = Path(directory)

        def candidate(name, source):
            path = temp / f"{name}.mzn"
            path.write_text(source, encoding="utf-8")
            return path

        def check(name, source, reference=REFERENCE, expected=None, **kwargs):
            result = evaluate(candidate(name, source), "readiness", SOLVER,
                              reference_source=reference, **kwargs)
            results[name] = result["accepted"] if expected is None else (
                not result["accepted"] and result["reason"] in expected)
            return result

        check("satisfaction", GOOD)
        check("changed_instances", GOOD, instances=[{"n": 3, "optimize": False}], instance_count=2)
        # The portfolio cannot enumerate, so the evaluator refuses a request for more than one solution.
        check("unsupported_enumeration", GOOD, expected={"unsupported_capability"}, solution_limit=3)
        check("minimization", OPTIMAL.replace("DIRECTION", "minimize"), reference=OPTIMIZING)
        check("maximization", OPTIMAL.replace("DIRECTION", "maximize"), reference=MAXIMIZING)
        check("malformed_output", MALFORMED, expected={"execution_error", "invalid_output"})
        check("empty_output", UNSATISFIABLE, expected={"no_solution"})
        check("timeout_cleanup", UNPROVABLE, reference=EASY_MIN, expected={"execution_timeout"}, execution_timeout=3)

        # Bug-class checks (readiness level 2).
        result = evaluate(candidate("optimization_timeout", UNPROVABLE), "readiness", SOLVER,
                          reference_source=EASY_MIN, execution_timeout=3)
        results["optimization_timeout"] = (result["reason"] == "execution_timeout"
                                           and all(item.get("solutions_received", 0) == 0
                                                   for item in result["instances"]))
        check("minimization_step_one", STEP, reference=STEP_REF)
        check("output_shapes", SHAPES, reference=SHAPES_REF)
        check("instance_shapes", SHAPED, reference=SHAPED_REF, instances=[SHAPED_INSTANCE], instance_count=2)
        result = evaluate(candidate("error_detail", FAILING), "readiness", SOLVER, reference_source=REFERENCE)
        results["error_detail"] = (result["reason"] == "execution_error"
                                   and "no_such_name" in json.dumps(result))
        check("stray_stdout", CHATTY)
        check("large_model", LARGE, reference=LARGE_REF, execution_timeout=120, reference_timeout=120)
        maximised = check("objective_values", OBJECTIVE_MAX, reference=OBJECTIVE_MAX_REF)
        minimised = check("objective_values", OBJECTIVE_MIN, reference=OBJECTIVE_MIN_REF)
        results["objective_values"] = maximised["accepted"] and minimised["accepted"]
        # The improving solutions Parasol prints, which end at the proven optimum.
        results["incumbents"] = improving_incumbents(check("incumbents", LEFT_OUT, reference=LEFT_OUT_REF))
        results["incumbents_maximize"] = improving_incumbents(
            check("incumbents_maximize", KNAPSACK, reference=KNAPSACK_REF), minimize=False)
        # Each instance must have been checked, not merely the first.
        ragged = check("ragged_field", RAGGED, reference=RAGGED_REFERENCE,
                       instances=RAGGED_INSTANCES, instance_count=3)
        results["ragged_field"] &= ragged["instances_checked"] == 3
        mixed = check("mixed_type_rows", MIXED, reference=MIXED_REFERENCE,
                      instances=MIXED_INSTANCES, instance_count=2)
        results["mixed_type_rows"] &= mixed["instances_checked"] == 2
        # The refusal names the field, so a model author can tell why it failed.
        refused = check("unbindable_field_refused", RAGGED, reference=REFUSED_REFERENCE,
                        expected={"execution_error"})
        results["unbindable_field_refused"] &= "Instance field `rows`" in refused.get("detail", "")
        for name, result in (("ragged_field", ragged), ("mixed_type_rows", mixed),
                             ("unbindable_field_refused", refused)):
            print(name, json.dumps({key: result.get(key) for key in
                                    ("accepted", "reason", "detail", "instances_checked")}),
                  file=sys.stderr)
        # Without a Gurobi licence the portfolio runs on, minus the solver that needed it.
        with patch.dict(os.environ, {"DCP_LICENCE_GUROBI": "none"}):
            unlicensed = check("licence_missing", OPTIMAL.replace("DIRECTION", "minimize"), reference=OPTIMIZING)
            results["licence_missing"] = results["licence_missing"] and unlicensed.get("licence") == "size-limited"
        results["isolation"] = isolation(temp)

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
