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
import shlex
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
    "cpmpy_python": {
        "name": "CPMpy",
        "environment": "Python 3 with CPMpy 1.0 and its OR-Tools 9.15 backend (`import cpmpy`, run with "
                       "`python3 model.py`).",
        "setup": "",
        "marker": r"cpmpy",
    },
    "minizinc_gecode": {
        "name": "MiniZinc",
        "environment": "MiniZinc 2.9.3 as the `minizinc` command with the Gecode solver "
                       "(`minizinc --solver gecode model.mzn data.dzn`), and Python 3 with the `minizinc` package.",
        "setup": "",
        "marker": r"minizinc|\.mzn\b",
    },
    "swipl_clpfd": {
        "name": "SWI-Prolog",
        "environment": "SWI-Prolog 9.2 as the `swipl` command (`swipl model.pl`), with library(clpfd) and "
                       "library(http/json), and Python 3.",
        "setup": "",
        "marker": r"swipl|clpfd|\.pl\b",
    },
    "idp_z3": {
        "name": "IDP-Z3",
        "environment": "Python 3 with IDP-Z3 0.12.1 (the `idp_engine` package, on Z3 4.11) and its "
                       "`idp-engine` command, which runs the `main` procedure of a `.idp` file.",
        "setup": "",
        "marker": r"idp_engine|idp-engine|\.idp\b",
    },
    "pumpkin_rust": {
        "name": "Pumpkin",
        "environment": "Rust 1.98 with the Pumpkin solver crates prebuilt in /opt/rust/deps, and Python 3. "
                       "Cargo cannot fetch crates without a network, so compile one file with `rustc --edition "
                       "2021 -O main.rs -o /tmp/main -L dependency=/opt/rust/deps --extern "
                       "pumpkin_solver=/opt/rust/deps/libpumpkin_solver-860777bad99b1a12.rlib --extern "
                       "serde_json=/opt/rust/deps/libserde_json-cd37fba7b8405efa.rlib` and run `/tmp/main`; "
                       "the compile counts toward the time limit.",
        "setup": "",
        "marker": r"pumpkin",
    },
    "hermax": {
        "name": "hermax",
        "environment": "Python 3.12 with the hermax package 1.3.0 (`import hermax`); run with `python3 model.py`. "
                       "NumPy is not installed.",
        "setup": "",
        "marker": r"hermax\.(?:model|core)|from\s+hermax\.",
    },
    "scip_python": {
        "name": "SCIP",
        "environment": "Python 3.12 with PySCIPOpt 6.3.0 (`from pyscipopt import Model`) and NumPy; run with "
                       "`python3 model.py`. There is no `scip` command.",
        "setup": "",
        "marker": r"pyscipopt",
    },
    "maxicp_java": {
        "name": "MaxiCP",
        "environment": "Java 21 with MaxiCP 0.0.3 and Gson 2.11 in /opt/java/maxicp.jar and /opt/java/gson.jar, "
                       "and Python 3. Run a one-file program with `java -cp /opt/java/maxicp.jar:/opt/java/gson.jar "
                       "Main.java`, or compile it first with `javac`; the compile counts toward the time limit.",
        "setup": "",
        "marker": r"maxicp",
    },
    "paramita_python": {
        "name": "Paramita",
        "environment": "Python 3.12 with Paramita 1.2.0 (`import paramita`), CaDiCaL 3.0.0, EvalMaxSAT2022, "
                       "and the `pblib` and `pysat` PB-to-CNF encoders prebuilt in the default plugin "
                       "directories; run with `python3 model.py`. NumPy is not installed.",
        "setup": "",
        "marker": r"paramita",
    },
    "gecode_cpp": {
        "name": "Gecode",
        "environment": "C++17 (g++ 12.2) with Gecode 6.2.0 (`libgecode-dev` headers in /usr/include/gecode) "
                       "and nlohmann/json 3.11 (`/usr/include/nlohmann/json.hpp`), and Python 3. Compile with "
                       "`g++ -std=c++17 -O2 main.cpp -o /tmp/main -lgecodesearch -lgecodeminimodel "
                       "-lgecodeset -lgecodefloat -lgecodeint -lgecodekernel -lgecodesupport` and run "
                       "`/tmp/main`; the compile counts toward the time limit.",
        "setup": "",
        "marker": r"gecode",
    },
    "eclipse_clp": {
        "name": "ECLiPSe",
        "environment": "ECLiPSe Prolog 7.2 as the `eclipse.exe` command (`/opt/eclipse/lib/x86_64_linux/eclipse.exe`, "
                       "e.g. `eclipse.exe -f model.ecl -e \"main, halt\" </dev/null`), with `ic`, `ic_global`, "
                       "`ic_mdd`, `ic_edge_finder`, `gfd`, `branch_and_bound`, `listut`, and `json` libraries "
                       "(no `eplex` LP solver), and Python 3.",
        "setup": "export PATH=/opt/eclipse/lib/x86_64_linux:$PATH; ",
        "marker": r"eclipse|\.ecl\b|lib\((?:ic|gfd)\)",
    },
    "parasol_minizinc": {
        "name": "Parasol-e",
        "environment": "Parasol-e: MiniZinc 2.9.7 as the `minizinc` command with the Parasol portfolio solver "
                       "(`minizinc --solver org.psp.parasol -p 4 model.mzn data.dzn`; the portfolio reads its "
                       "schedule from `static-schedules`, so run `cp -r /app/static-schedules .` first), and Python 3 "
                       "without the `minizinc` package.",
        "setup": "",
        "marker": r"parasol|minizinc|\.mzn\b",
    },
    "clingo_dl_cpp": {
        "name": "clingo-dl",
        "environment": "g++ 12 and CMake, with the clingo 5.8.3 and clingo-dl 1.5.1 libraries and headers in "
                       "/opt/clingo (`clingo.hh`, `clingo-dl.h`; no `clingo` command or Python package), the "
                       "nlohmann/json headers, and Python 3. Compile a one-file program with `g++ -std=c++17 -O2 "
                       "model.cpp -o /tmp/model -I/opt/clingo/include -L/opt/clingo/lib -lclingo-dl -lclingo "
                       "-Wl,-rpath,/opt/clingo/lib` and run `/tmp/model`; the compile counts toward the time limit.",
        "setup": "",
        "marker": r"clingo-dl|clingodl|&diff",
    },
    "exact": {
        "name": "Exact",
        "environment": "Python 3.12 with the Exact pseudo-Boolean solver package 2.2.1 (`import exact`); "
                       "run with `python3 model.py`. NumPy is not installed.",
        "setup": "",
        "marker": r"from\s+exact\b|import\s+exact\b|\bExact\s*\(",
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


def run_submission(solver_id, files, timeout, memory_mb=2048, run=None, args=()):
    """Run a submission as the judge does, as `sh run.sh ARGS`. `run` replaces run_in_image (tests)."""
    run = run or run_in_image
    tail = "".join(" " + shlex.quote(a) for a in args)
    script = f"{solver(solver_id)['setup']}cp -r /input /tmp/work && cd /tmp/work && exec sh run.sh{tail}"
    return run(solver_id, files, script, timeout, memory_mb=memory_mb)


def _object(text):
    try:
        return isinstance(json.loads(text), dict)
    except ValueError:
        return False


def extract_solution(stdout):
    """The JSON object a run printed: all of stdout when that is one object, else the longest
    block at the end of stdout that is one (an indented object after log lines), else the
    last line that is one. Reading the last line first would take an inner line of an
    indented object, such as one element of a list, for the answer."""
    lines = stdout.strip().splitlines()
    for start, line in enumerate(lines):
        if line.lstrip().startswith("{"):
            block = "\n".join(lines[start:]).strip()
            if _object(block):
                return block
    for line in reversed(lines):
        if line.strip() and _object(line.strip()):
            return line.strip()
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
    if hasattr(benchmark, "judge"):  # a benchmark that runs the submission on several instances
        try:
            files = submission_files(folder)
        except ValueError as error:
            return {"status": "no_submission", "detail": str(error)}
        return benchmark.judge(task, solver_id, files, timeout=timeout, memory_mb=memory_mb, run=run)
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
