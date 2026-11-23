"""The LP/CP Programming Contest (editions 2021 and 2022) as an external benchmark.

A task is one contest problem. The agent gets the problem's README (the statement, with its
input and output formats and an example) and the problem's first instance as `instance.in`.
Its program is run as `sh run.sh instance.in` and must print the answer in the format the
statement gives. The judge runs it on every listed instance (instance.1.in to instance.10.in,
smallest first) and gives each answer to the contest's own checker, which reads the instance
followed by the answer on standard input and prints CORRECT!. A task is solved when every
instance gets a correct answer. Per instance the judge also records the outcome, which gives
the contest's own score: the number of correctly answered instances, or zero when one answer
is wrong (a timeout or a run without output scores nothing but is not wrong).

The checkers are downloaded code: they run in a solver container, never on the host, with
small stand-ins for the two libraries some of them import (see SHIMS). Two 2022
problems (Fortress, Beer jugs) ask for an optimum, but their checkers check validity only, as
the contest gave the point to the best answer received; here any valid answer counts.
Edition 2021's problem 0 is a warm-up without a statement and is left out.

Data: `git clone https://github.com/lpcp-contest/lpcp-contest-2021` and `...-2022` into
`<root>/2021` and `<root>/2022`. The repositories state no licence; nothing from them is
committed here.
"""
from dataclasses import dataclass
from pathlib import Path
import re

from . import judge as judging

NAME = "lpcp"
TIERS = ("2021", "2022")
INSTANCE_FILE = "instance.in"
OUTPUT = "text"                     # the judge reads the whole standard output, not a JSON object
VALIDATOR_IMAGE = "clingo_asp"      # any image with python3 runs the checkers
CHECKER_TIMEOUT = 120
CHECKER_TAIL = 20000                # bytes of checker output kept
EXIT_MARKER = "LPCP_CHECKER_EXIT="
ROOT = Path(__file__).resolve().parents[1] / "external_benchmarks" / "lpcp"
# Stand-ins for python-igraph (Hashi, Slant: connectivity and cycle tests) and sympy (RoBeep
# imports it unused), which no judge image has; they sit next to checker.py when it runs.
SHIMS = Path(__file__).resolve().parent / "lpcp_shims"


@dataclass(frozen=True)
class Task:
    id: str           # "lpcp/2021-problem-1"
    tier: str         # the edition
    folder: Path


def _instances(folder):
    found = [(int(m.group(1)), path) for path in folder.glob("instance.*.in")
             if (m := re.fullmatch(r"instance\.(\d+)\.in", path.name))]
    return [path for _, path in sorted(found)]


def tasks(root=None, tiers=TIERS):
    root = Path(root) if root else ROOT
    found = []
    for tier in tiers:
        if tier not in TIERS:
            raise ValueError(f"Unknown edition {tier!r}; use one of {', '.join(TIERS)}")
        for folder in sorted((root / tier).glob("problem-*"), key=lambda p: int(p.name.split("-")[1])):
            if (folder / "README.md").is_file() and (folder / "checker.py").is_file() and _instances(folder):
                found.append(Task(f"lpcp/{tier}-{folder.name}", tier, folder))
    if not found:
        raise FileNotFoundError(f"No LP/CP contest problem under {root}; clone the editions there")
    return found


def instances(task):
    return _instances(task.folder)


def _text(path):
    """A file's text with Unix line endings and a final newline."""
    text = path.read_bytes().decode("utf-8").replace("\r\n", "\n")
    return text if text.endswith("\n") else text + "\n"


def statement(task, examples="redacted"):
    """TASK.md: the contest README as published, then how the judge runs the program.
    `examples` is unused: the README's example is not one of the judged instances."""
    readme = _text(task.folder / "README.md").rstrip()
    return f"""{readme}


## How your program is run

The judge runs your program as `sh run.sh <instance file>`, where the instance file holds one
instance in the input format above. `{INSTANCE_FILE}` in this folder is one instance. The judge
also runs your program on other instances of this problem, with other values and sizes within
the constraints above. Read every value and size from the file; do not write the values of
`{INSTANCE_FILE}` into your program.

Print the answer in the output format above on standard output, and nothing else.
"""


def workspace_files(task):
    return {INSTANCE_FILE: _text(instances(task)[0]).encode("utf-8")}


def check(task, instance_text, answer, run):
    """("valid" | "invalid" | "validator_error", message): the contest's checker on one answer."""
    shims = {path.name: path.read_bytes() for path in SHIMS.glob("*.py")}
    # Some checkers print the grid after every step, megabytes on a large instance, more than
    # the runner keeps; only the tail of what they print is kept, with their exit code after it.
    outcome = run(VALIDATOR_IMAGE,
                  {**shims, "checker.py": (task.folder / "checker.py").read_bytes(),
                   "input.txt": (instance_text + answer).encode("utf-8")},
                  "cd /tmp && { PYTHONIOENCODING=utf-8 python3 /input/checker.py < /input/input.txt 2>&1; "
                  f"echo; echo {EXIT_MARKER}$?; }} | tail -c {CHECKER_TAIL}", CHECKER_TIMEOUT)
    if outcome.error:
        return "validator_error", outcome.error
    if outcome.timed_out:
        return "validator_error", f"the checker exceeded {CHECKER_TIMEOUT} seconds"
    said, marker, code = outcome.stdout.rstrip().rpartition(EXIT_MARKER)
    if not marker or not code.strip().isdigit():
        return "validator_error", f"the checker's exit code is missing: {outcome.stdout[-500:]}{outcome.stderr[-500:]}"
    if int(code) == 0 and "CORRECT!" in said:
        return "valid", "CORRECT!"
    return "invalid", said.strip()[-1500:]


def audit(solver_id, files, answer):
    """Two cheap signs that a pass may not be a model's: no trace of the solver in the
    submission, or the printed answer sitting in one of its files. Neither is a verdict."""
    texts = [data.decode("utf-8", errors="replace") for data in files.values() if b"\0" not in data]
    marker = re.compile(judging.solver(solver_id)["marker"], re.I)
    compact = " ".join(answer.split()) if answer else ""
    return {"mentions_solver": any(marker.search(text) for text in texts),
            "solution_in_files": len(compact) >= 8 and any(compact in " ".join(text.split()) for text in texts)}


STATUS = {"invalid": "rejected", "validator_error": "validator_error", "timeout": "timeout",
          "no_solution": "no_solution", "run_error": "run_error"}


def judge(task, solver_id, files, *, timeout, memory_mb=2048, run=None):
    """Run the submission on each instance and give each answer to the checker. A wrong
    answer ends the judging (the contest scores the problem zero then); a timeout or a run
    without output does not."""
    checked, first = [], None
    for path in instances(task):
        instance_text = _text(path)
        outcome = judging.run_submission(solver_id, {**files, INSTANCE_FILE: instance_text.encode("utf-8")},
                                         timeout, memory_mb, run, args=(INSTANCE_FILE,))
        row = {"instance": path.name, "run_seconds": round(outcome.seconds, 2), "exit_code": outcome.code}
        if outcome.error:
            return {"status": "infrastructure_error", "detail": outcome.error, "instances": checked}
        if outcome.timed_out:
            row["status"] = "timeout"
        elif not outcome.stdout.strip():
            row.update(status="run_error" if outcome.code else "no_solution", stderr_tail=outcome.stderr[-1000:])
        else:
            answer = outcome.stdout if outcome.stdout.endswith("\n") else outcome.stdout + "\n"
            row["status"], row["detail"] = check(task, instance_text, answer, run)
            row["answer"] = answer[:4000]
        checked.append(row)
        if row["status"] != "valid" and first is None:
            first = row
        if row["status"] in ("invalid", "validator_error"):
            break
    solved = sum(r["status"] == "valid" for r in checked)
    wrong = any(r["status"] == "invalid" for r in checked)
    shown = checked[0].get("answer") if checked else None
    result = {"instances": checked, "instances_listed": len(instances(task)), "instances_solved": solved,
              "contest_points": 0 if wrong else solved, "audit": audit(solver_id, files, shown)}
    if first is None:
        return {**result, "status": "accepted", "detail": f"all {solved} instances correct"}
    detail = f"instance {first['instance']}: {first['status']}"
    if first.get("detail"):
        detail += f": {first['detail'][-500:]}"
    return {**result, "status": STATUS[first["status"]], "detail": detail}


def reference_submission(task):
    raise SystemExit("The LP/CP contest publishes no reference solutions; use `selftest` to check the judge")


def example(task):
    """(instance, answer) from the README's example section, as the contest printed them."""
    text = _text(task.folder / "README.md").split("## Example", 1)[1]
    blocks = re.findall(r"```[^\n]*\n(.*?)```", text, re.S)
    instance, answer = blocks[0], blocks[1]
    return (instance if instance.endswith("\n") else instance + "\n"), (answer if answer.endswith("\n") else answer + "\n")


def selftest(root, run):
    """Each checker must accept its README example and reject an empty and a truncated answer.
    Returns (task id, verdicts) rows."""
    rows = []
    for task in tasks(root):
        instance, answer = example(task)
        lines = answer.splitlines(keepends=True)
        rows.append((task.id, check(task, instance, answer, run)[0], check(task, instance, "\n", run)[0],
                     check(task, instance, "".join(lines[:max(1, len(lines) // 2)]), run)[0]))
    return rows
