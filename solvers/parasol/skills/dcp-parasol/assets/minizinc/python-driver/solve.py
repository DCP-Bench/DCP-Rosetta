"""Run a MiniZinc model on Parasol from Python, with a time limit of our own, and read what it prints.

Parasol has no time-limit option and prints DZN, so a program drives it as a subprocess: it reads the
stream line by line (each solution ends with `----------`, a proof with `==========`) and ends the whole
process group when the time is up.
"""
import os
import signal
import subprocess
import threading

TIME_LIMIT = 30  # seconds, enforced here: Parasol ignores MiniZinc's --time-limit


def solve(model, data=(), cores=4):
    command = ["minizinc", "--solver", "org.psp.parasol", "-p", str(cores), model, *data]
    # Own process group, so that ending Parasol ends the solvers it started too.
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                               start_new_session=True)
    # A timer ends the process group when the time is up, even if Parasol is silent: the read below then ends.
    timer = threading.Timer(TIME_LIMIT, lambda: os.killpg(process.pid, signal.SIGTERM))
    timer.start()
    best, status, block = None, "unknown", []
    for line in process.stdout:
        line = line.rstrip("\n")
        if line == "----------":
            values = dict(map(str.strip, statement.split(" = ", 1)) for statement in " ".join(block).split(";") if " = " in statement)
            best, block = values, []
            status = "feasible"
        elif line == "==========":
            status = "optimal"
            break
        elif line.startswith("====="):
            status = line.strip("=").lower()  # unsatisfiable, unknown, ...
            break
        elif not line.startswith("%"):
            block.append(line)
    timer.cancel()
    try:
        os.killpg(process.pid, signal.SIGTERM)  # the proof or the verdict is in: stop what is left running
    except ProcessLookupError:
        pass
    errors = process.stderr.read()
    process.wait()
    if best is None and status == "unknown" and "Error" in errors:
        raise RuntimeError(errors.strip().splitlines()[-1])  # Parasol exits 0 even when the model is invalid
    return status, best


if __name__ == "__main__":
    status, solution = solve("model.mzn")
    print("optimal:", status == "optimal")
    print("objective:", solution["_objective"], "take:", solution["take"])
