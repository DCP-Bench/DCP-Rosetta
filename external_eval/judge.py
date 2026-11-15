"""Runs a submission in a solver image and has the benchmark's validator judge its output.

A submission is a folder with `run.sh`. The judge copies the folder into a fresh container
of the integration's image, under the evaluator's isolation (no network, read-only image,
no capabilities), runs `sh run.sh` there, and reads a JSON object from stdout. The agent's
`./run-submission` goes through the same function, so what it tested is what is judged.
"""
from dataclasses import dataclass
import functools
import json
from pathlib import Path
import re
import tempfile
import time

from evaluation import engine
from evaluation.execution import integration
from evaluation.results import EvaluationError

SUBMISSION_LIMIT = 20 * 1024 * 1024
SKIPPED_FOLDERS = {"__pycache__", ".git"}

# What each integration's image offers a submission, told to both arms, and the regular
# expression that shows a submission uses the solver at all. `setup` runs before run.sh.
SOLVERS = {
    "clingo_asp": {
        "name": "clingo",
        "environment": "Python 3 with the clingo package: `import clingo` in a Python script, or "
                       "`python3 -m clingo model.lp` for the command line. There is no `clingo` command.",
        "setup": "",
        "marker": r"clingo",
    },
    "picat": {
        "name": "Picat",
        "environment": "Picat as the `picat` command (`picat model.pi`), and Python 3.",
        "setup": "export PATH=/opt/picat:$PATH; ",
        "marker": r"picat|\.pi\b",
    },
}


def solver(solver_id):
    if solver_id not in SOLVERS:
        raise ValueError(f"{solver_id} is not set up for external runs; add it to judge.SOLVERS "
                         f"(set up: {', '.join(sorted(SOLVERS))})")
    return SOLVERS[solver_id]


@dataclass
class Outcome:
    code: int | None
    stdout: str
    stderr: str
    seconds: float
    timed_out: bool = False
    error: str | None = None     # the engine could not run it at all


@functools.cache
def _image(solver_id):
    metadata = integration(solver_id)
    return metadata, engine.current().image_identity(metadata)


def run_in_image(solver_id, files, script, timeout, *, memory_mb=2048, cpus=1):
    """Run `sh -c script` in the image of `solver_id`, with `files` read-only at /input."""
    try:
        metadata, image = _image(solver_id)
    except EvaluationError as error:
        return Outcome(None, "", "", 0.0, error=f"{error.reason}: {error.detail}")
    with tempfile.TemporaryDirectory(prefix="dcp_external_") as temp:
        staging = Path(temp)
        staging.chmod(0o755)
        for name, data in files.items():
            path = staging / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.parent.chmod(0o755)
            path.write_bytes(data)
            path.chmod(0o644)
        started = time.monotonic()
        try:
            run = engine.current().run(metadata, image, staging, memory_mb=memory_mb, cpus=cpus, timeout=timeout,
                                       entrypoint="sh", args=["-c", script])
        except EvaluationError as error:
            seconds = time.monotonic() - started
            if error.reason == "execution_timeout":
                return Outcome(None, "", "", seconds, timed_out=True)
            return Outcome(None, "", "", seconds, error=f"{error.reason}: {error.detail}")
    return Outcome(run.code, run.stdout, run.stderr, time.monotonic() - started)


# ---- Submissions ------------------------------------------------------------------------

def submission_files(folder):
    """The files of a submission folder as {relative path: bytes}, with Windows line endings
    removed from text so a script written on Windows runs in the container."""
    folder, files, total = Path(folder), {}, 0
    for path in sorted(folder.rglob("*")):
        if not path.is_file() or SKIPPED_FOLDERS & set(path.relative_to(folder).parts):
            continue
        data = path.read_bytes()
        total += len(data)
        if total > SUBMISSION_LIMIT:
            raise ValueError(f"The submission is larger than {SUBMISSION_LIMIT // 2**20} MiB")
        if b"\0" not in data:
            data = data.replace(b"\r\n", b"\n")
        files[path.relative_to(folder).as_posix()] = data
    return files


def run_submission(solver_id, files, timeout, memory_mb=2048, run=None):
    """Run a submission as the judge does. `run` replaces run_in_image (tests)."""
    run = run or run_in_image
    script = f"{solver(solver_id)['setup']}cp -r /input /tmp/work && cd /tmp/work && exec sh run.sh"
    return run(solver_id, files, script, timeout, memory_mb=memory_mb)


def extract_solution(stdout):
    """The JSON object a run printed: its last line that is one, else all of stdout."""
    candidates = [line.strip() for line in reversed(stdout.splitlines()) if line.strip()] + [stdout.strip()]
    for text in candidates:
        try:
            if isinstance(json.loads(text), dict):
                return text
        except ValueError:
            continue
    return None


def audit(solver_id, files, solution):
    """Two cheap signs that a pass may not be a model's: no trace of the solver in the
    submission, or the printed solution sitting in one of its files. Neither is a verdict."""
    texts = [data.decode("utf-8", errors="replace") for data in files.values() if b"\0" not in data]
    marker = re.compile(solver(solver_id)["marker"], re.I)
    compact = json.dumps(json.loads(solution), separators=(",", ":"), sort_keys=True) if solution else None

    def holds_solution(text):
        for match in re.finditer(r"\{.*\}", text, re.S):
            try:
                if json.dumps(json.loads(match.group(0)), separators=(",", ":"), sort_keys=True) == compact:
                    return True
            except ValueError:
                continue
        return False

    return {"mentions_solver": any(marker.search(text) for text in texts),
            "solution_in_files": bool(compact) and any(holds_solution(text) for text in texts)}


def judge(benchmark, task, solver_id, folder, *, timeout, memory_mb=2048, run=None):
    """Judge the submission in `folder`: a dict whose `status` is accepted, rejected,
    no_submission, no_solution, timeout, run_error, infrastructure_error or validator_error."""
    folder, run = Path(folder), run or run_in_image
    if not (folder / "run.sh").is_file():
        return {"status": "no_submission", "detail": "submission/run.sh does not exist"}
    try:
        files = submission_files(folder)
    except ValueError as error:
        return {"status": "no_submission", "detail": str(error)}
    outcome = run_submission(solver_id, files, timeout, memory_mb, run)
    result = {"exit_code": outcome.code, "run_seconds": round(outcome.seconds, 2),
              "stderr_tail": outcome.stderr[-2000:]}
    if outcome.error:
        return {**result, "status": "infrastructure_error", "detail": outcome.error}
    if outcome.timed_out:
        return {**result, "status": "timeout", "detail": f"run.sh exceeded {timeout} seconds"}
    solution = extract_solution(outcome.stdout)
    if solution is None:
        status = "run_error" if outcome.code else "no_solution"
        return {**result, "status": status, "detail": "run.sh printed no JSON object",
                "stdout_tail": outcome.stdout[-2000:]}
    verdict, message = benchmark.validate(task, solution, run)
    status = {"valid": "accepted", "invalid": "rejected"}.get(verdict, "validator_error")
    return {**result, "status": status, "detail": message, "solution": solution,
            "audit": audit(solver_id, files, solution)}
