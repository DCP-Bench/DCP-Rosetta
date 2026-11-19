"""DCP-Bench-Open as an external benchmark: the same agent setup as ASP-Bench, judged by our
own reference models.

A task is one problem with at least three listed instances. The agent gets the problem
description, the names and shapes of the instance fields and of the outputs to print, and the
first instance as `instance.json`. Its program is run as `sh run.sh <instance file>` and must
print one JSON object holding exactly the declared outputs. The judge runs it on every listed
instance (at most JUDGED_INSTANCES), the visible one and the hidden ones, and checks each
printed solution against the problem's CPMpy reference: the values must extend to a solution
of the reference, and reach its proven optimum on an optimisation problem. One failed instance
fails the task. The reference runs on the host; it is this repository's trusted dataset code.
"""
from dataclasses import dataclass
import json
from pathlib import Path

from bench.dcp_bench.reference import ReferenceSession
from evaluation.results import EvaluationError
from generation import brief as briefs

from . import judge as judging

NAME = "dcpbench"
TIERS = ("multi",)          # problems with at least MIN_INSTANCES listed instances
VALIDATOR_IMAGE = None      # the reference checks run on the host
MIN_INSTANCES = 3
JUDGED_INSTANCES = 5
REFERENCE_TIMEOUT = 120
INSTANCE_FILE = "instance.json"
ROOT = Path(__file__).resolve().parents[1]
# Problems that the skills of the frameworks studied (clingo, CPMpy, MiniZinc, SWI-Prolog,
# Picat, MaxiCP, IDP-Z3, Pumpkin, hermax, SCIP) name as examples, measured on 2026-11-18/19.
# They would favour the runs with a skill, so they are left out.
SKILL_EXAMPLES = {"csplib_054_n_queens", "knapsack", "jobshop", "hidato", "knights_tour", "n_puzzle",
                  "session1_magic_square", "session2_subset_sum", "csplib_049_number_partitioning",
                  "csplib_012_nonogram", "sudoku", "assignment_costs"}


@dataclass(frozen=True)
class Task:
    id: str           # "dcp/<problem>"
    tier: str
    problem: str


def tasks(root=None, tiers=TIERS):
    """Every problem with at least MIN_INSTANCES listed instances, in name order. `root` is
    the dataset folder (default: this checkout's bench/dataset)."""
    root = Path(root) if root else ROOT / "bench" / "dataset"
    found = []
    for tier in tiers:
        if tier not in TIERS:
            raise ValueError(f"Unknown tier {tier!r}; use one of {', '.join(TIERS)}")
        for folder in sorted(p for p in root.iterdir() if p.is_dir()):
            if folder.name not in SKILL_EXAMPLES and len(briefs.instance_rows(folder.name)) >= MIN_INSTANCES:
                found.append(Task(f"dcp/{folder.name}", tier, folder.name))
    if not found:
        raise FileNotFoundError(f"No DCP-Bench-Open problem with {MIN_INSTANCES}+ instances under {root}")
    return found


def instances(task):
    rows = [row for row in briefs.instance_rows(task.problem) if isinstance(row, dict)]
    return rows[:JUDGED_INSTANCES]


def _shape(value):
    return value if isinstance(value, str) else json.dumps(value)


def statement(task, examples="redacted"):
    """TASK.md: the description, the input and the output it must print. `examples` is unused
    (DCP-Bench-Open descriptions print no output example)."""
    b = briefs.brief(task.problem)
    fields = "\n".join(f"- `{name}`: {_shape(shape)}" for name, shape in b["instance_fields"].items())
    outputs = "\n".join(f"- `{name}`: {_shape(shape)}" for name, shape in b["declared_outputs"].items())
    goal = {"satisfaction": "Find any solution that satisfies every constraint.",
            "minimize": "Find a solution that satisfies every constraint and has the smallest possible objective value.",
            "maximize": "Find a solution that satisfies every constraint and has the largest possible objective value."}[b["objective"]]
    return f"""# {task.problem.replace('_', ' ')}

{b['description'].strip()}

## Input

The judge runs your program as `sh run.sh <instance file>`. The instance file is a JSON object
with these fields (a name or note field may also be present; ignore it):

{fields}

`{INSTANCE_FILE}` in this folder is one instance. The judge also runs your program on other
instances of this problem: the same fields with other values and sizes. Sizes in the
description and the shapes in this file are those of `{INSTANCE_FILE}`. Read every value and
size from the file; do not write the values of `{INSTANCE_FILE}` into your program.

## Output

Print one JSON object with exactly these keys, and nothing else on standard output:

{outputs}

Integers are JSON numbers, Booleans may be `true`/`false` or 0/1, and lists are JSON lists of
the shape given.

{goal}
"""


def workspace_files(task):
    first = instances(task)[0]
    return {INSTANCE_FILE: (json.dumps(first, indent=1) + "\n").encode("utf-8")}


def _source(task):
    return (ROOT / "bench" / "dataset" / task.problem / f"{task.problem}.cpmpy.py").read_text(encoding="utf-8")


def check(task, instance, solution_text):
    """("valid" | "invalid" | "validator_error", message) for one printed solution."""
    try:
        solution = json.loads(solution_text)
    except ValueError as error:
        return "invalid", f"not JSON: {error}"
    try:
        session = ReferenceSession(_source(task), instance, REFERENCE_TIMEOUT)
    except EvaluationError as error:
        return "validator_error", f"{error.reason}: {error.detail}"
    try:
        session.check(solution)
        return "valid", "accepted"
    except EvaluationError as error:
        kind = "validator_error" if error.reason in ("reference_timeout", "reference_error") else "invalid"
        return kind, f"{error.reason}: {error.detail}"
    finally:
        session.close()


def judge(task, solver_id, files, *, timeout, memory_mb=2048, run=None):
    """Run the submission on each judged instance and check every printed solution."""
    checked = []
    for index, instance in enumerate(instances(task)):
        name = instance.get("name", f"#{index}")
        data = dict(files)
        data[INSTANCE_FILE] = json.dumps(instance).encode("utf-8")
        outcome = judging.run_submission(solver_id, data, timeout, memory_mb, run, args=(INSTANCE_FILE,))
        base = {"instances": checked, "run_seconds": round(outcome.seconds, 2), "exit_code": outcome.code,
                "stderr_tail": outcome.stderr[-2000:]}
        if outcome.error:
            return {**base, "status": "infrastructure_error", "detail": outcome.error}
        if outcome.timed_out:
            checked.append({"instance": name, "status": "timeout"})
            return {**base, "status": "timeout", "detail": f"instance {name}: run.sh exceeded {timeout} seconds"}
        solution = judging.extract_solution(outcome.stdout)
        if solution is None:
            checked.append({"instance": name, "status": "no_solution"})
            return {**base, "status": "run_error" if outcome.code else "no_solution",
                    "detail": f"instance {name}: run.sh printed no JSON object", "stdout_tail": outcome.stdout[-2000:]}
        verdict, message = check(task, instance, solution)
        checked.append({"instance": name, "status": verdict, "detail": message, "solution": solution[:4000]})
        if verdict != "valid":
            status = "rejected" if verdict == "invalid" else "validator_error"
            return {**base, "status": status, "detail": f"instance {name}: {message}", "solution": solution,
                    "audit": judging.audit(solver_id, files, solution)}
    return {"status": "accepted", "detail": f"all {len(checked)} instances accepted", "instances": checked,
            "solution": checked[-1]["solution"] if checked else None,
            "audit": judging.audit(solver_id, files, checked[-1]["solution"]) if checked else None}


DRIVER = r'''import json, sys
import numpy as np
sys.path.insert(0, ".")
from dcp_bench.reference import load_reference, SOLVER_OPTIONS

def value(e):
    if isinstance(e, (list, tuple)):
        return [value(x) for x in e]
    if isinstance(e, np.ndarray):
        return [value(x) for x in e.tolist()]
    v = e.value() if hasattr(e, "value") else e
    if isinstance(v, np.ndarray):
        return v.tolist()
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    return int(v)

instance = json.load(open(sys.argv[1]))
model, outputs = load_reference(open("reference.cpmpy.py").read(), instance)
assert model.solve(solver="ortools", **SOLVER_OPTIONS)
print(json.dumps({name: value(e) for name, e in outputs.items()}))
'''


def reference_submission(task):
    """The problem's own reference as a submission for the cpmpy_python image, to check the
    pipeline end to end without an agent."""
    package = ROOT / "bench" / "dcp_bench"
    return {"run.sh": b'python3 driver.py "$1"\n', "driver.py": DRIVER.encode(),
            "reference.cpmpy.py": _source(task).encode("utf-8"),
            "dcp_bench/__init__.py": b"", "dcp_bench/reference.py": (package / "reference.py").read_bytes(),
            "dcp_bench/results.py": (package / "results.py").read_bytes()}
