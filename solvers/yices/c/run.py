"""Runs inside the yices_c image only. Candidate code never runs on the host.

Compiles /input/model.c with the prebuilt driver (/opt/c/driver.o, from c/driver.c) into one
binary, runs it once, and turns a crash or a missing status into an `error` record with the
tail of the candidate's stderr. The driver owns main(), the solving, the enumeration and the
protocol records.

The compile defines DCP_ROSETTA, so a submission's standalone run block (its own main, kept
under `#ifndef DCP_ROSETTA`) is left out, and force-includes /opt/c/dcp.h, so a create_model
with another signature is a compile error. An implicit function declaration is an error too:
a call to a function that does not exist (an old dcp_minimize, a misspelt Yices call) fails at
its line, not at the link.
"""
import json
from pathlib import Path
import signal
import subprocess
import sys
import time

sys.path.insert(0, "/opt/runner")
from runtime import finish

STATUS_WRITTEN = 79  # the driver's exit code after it wrote a status record
TAIL = 3000
COMPILE = ["gcc", "-std=gnu11", "-O2", "-DDCP_ROSETTA", "-include", "/opt/c/dcp.h",
           "-Werror=implicit-function-declaration", "-I/opt/c", "-I/opt/yices/include",
           "/input/model.c", "/opt/c/driver.o", "-L/opt/yices/lib",
           "-lyices", "-lcjson", "-lgmp", "-lm", "-o", "/tmp/candidate"]


def tail(text):
    text = text.strip()
    return text if len(text) <= TAIL else "..." + text[-TAIL:]


def main():
    request = json.loads(Path("/input/request.json").read_text())
    if request.get("legacy"):
        return finish("unsupported", "This integration has no legacy submission format")
    if not Path("/input/model.c").is_file():
        return finish("error", "No submission was staged at /input/model.c")

    before = time.monotonic()
    try:
        compiled = subprocess.run(COMPILE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                  text=True, timeout=request["compilation_timeout"])
    except subprocess.TimeoutExpired:
        return finish("compilation_error", "Compilation timed out")
    print(compiled.stderr, file=sys.stderr)
    if compiled.returncode:
        return finish("compilation_error", "C compilation failed: " + tail(compiled.stderr))
    print(f"Compilation: {time.monotonic() - before:.3f}s", file=sys.stderr)

    errors = open("/tmp/candidate.stderr", "w+")
    try:
        # The candidate inherits stdout: the driver writes the protocol records itself, and
        # stops its own search a little before this budget.
        result = subprocess.run(["/tmp/candidate"], input=json.dumps(request), text=True,
                                stderr=errors, timeout=request["execution_timeout"])
    except subprocess.TimeoutExpired:
        errors.seek(0)
        print(errors.read(), file=sys.stderr)
        return finish("timeout", "C execution exceeded limit")
    errors.seek(0)
    stderr = errors.read()
    print(stderr, file=sys.stderr)
    if result.returncode == STATUS_WRITTEN:
        return
    if result.returncode < 0:
        try:
            how = f"killed by signal {signal.Signals(-result.returncode).name}"
        except ValueError:
            how = f"killed by signal {-result.returncode}"
    else:
        how = f"exited with code {result.returncode} before reporting a status"
    finish("error", f"C process {how}. {tail(stderr)}".strip())


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        import traceback
        traceback.print_exc(file=sys.stderr)
        finish("error", str(error))
