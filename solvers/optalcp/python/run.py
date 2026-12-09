"""Runner protocol for the optalcp_python integration. Runs inside the image only.

A submission defines `create_model(instance)` returning `(model, outputs)`, where `model`
is an `optalcp.Model` and `outputs` maps each declared output name to OptalCP variables
(or integer constants). The runner does its own solving: `runtime.py` has no OptalCP
branch, and the shared runner must not change for one solver.

OptalCP's Python package ships no solver. It finds one through `OPTALCP_SOLVER`, then the
pip packages `optalcp_bin` (full), `optalcp_bin_academic` and `optalcp_bin_preview`, then
`optalcp` on `PATH`. The image installs only the API. The evaluator binds a licensed
install as a directory that `PYTHONPATH` points at (metadata.json `licence`), so the
academic or full package is found without the image holding it. Without that binding the
run reports `OptalCP solver not found`, which the licence declaration catches as
`licence_unavailable`.

The Preview edition is not used: it reports objective values only, every variable is
absent from its solutions, and this benchmark checks solution values.

Enumeration: the first solve runs to a proven optimum when the submission sets an
objective, then the objective is pinned to that value. Every later solve asks for one
solution (`solutionLimit` 1), after a no-good over the declared output variables, until
the solver reports infeasibility.
"""
import asyncio
import contextlib
import importlib.util
import json
import numbers
import os
from pathlib import Path
import signal
import sys
import time

sys.path.insert(0, "/opt/runner")
from runtime import emit, finish, flatten, mapped  # noqa: E402

INPUT = Path("/input")
# Each (sense, expression) the submission passes to Model.minimize or Model.maximize.
OBJECTIVES = []


def protocol_stream():
    """Give the JSONL protocol its own copy of fd 1 and send fd 1 to stderr.

    The OptalCP binary and the Python API write their log to the process's standard
    output, so the protocol cannot share it."""
    protocol = os.dup(1)
    os.dup2(2, 1)
    sys.stdout = os.fdopen(protocol, "w", buffering=1)


def record_objectives(optalcp):
    """Remember the objective the submission sets, since the runner has to pin it."""
    for name in ("minimize", "maximize"):
        original = getattr(optalcp.Model, name)

        def recording(self, expr, _original=original, _name=name):
            OBJECTIVES.append((_name, expr))
            return _original(self, expr)

        setattr(optalcp.Model, name, recording)


def load(optalcp, instance):
    spec = importlib.util.spec_from_file_location("candidate", str(INPUT / "model.py"))
    module = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(sys.stderr):
        spec.loader.exec_module(module)
        create_model = getattr(module, "create_model", None) or module.build
        returned = create_model(instance)
    if not isinstance(returned, tuple) or len(returned) != 2:
        raise ValueError("create_model(instance) must return (model, outputs)")
    model, outputs = returned
    if not isinstance(model, optalcp.Model):
        raise ValueError("create_model(instance) must return an optalcp.Model")
    if not isinstance(outputs, dict) or not outputs:
        raise ValueError("create_model(instance) must return a nonempty output dictionary")
    return model, outputs


def reader(optalcp, solution):
    """Each declared leaf read from the solution: an integer, or a Boolean for a BoolVar."""
    def read(leaf):
        if isinstance(leaf, optalcp.BoolVar):
            value = solution.get_value(leaf)
            if value is None:
                raise ValueError("A declared output has no value in the solution")
            return bool(value)
        if isinstance(leaf, optalcp.IntVar):
            value = solution.get_value(leaf)
            if value is None:
                raise ValueError("A declared output has no value in the solution")
            return int(value)
        if isinstance(leaf, bool):
            return leaf
        if isinstance(leaf, numbers.Integral):
            return int(leaf)
        raise ValueError("Declared outputs must be OptalCP variables or integer constants, "
                         f"not {type(leaf).__name__} (reify an expression into a variable)")
    return read


def variables_of(optalcp, outputs):
    """The variables under the declared outputs, each once."""
    found = []
    for leaf in flatten(outputs):
        if isinstance(leaf, (optalcp.IntVar, optalcp.BoolVar)) and not any(leaf is f for f in found):
            found.append(leaf)
    return found


def whole(value):
    """An objective value as the protocol's integer; OptalCP reports it as a float."""
    if value is None or not float(value).is_integer():
        raise ValueError(f"The objective must take integer values, got {value!r}")
    return int(value)


class Incumbents:
    """The improving solutions of the optimisation solve, written to the protocol as found.

    OptalCP calls `found` with each solution it finds; its objective is the model's own, in
    the direction the submission set, and `solve_time` counts from the search's start. They
    go straight to the protocol's stream: during the solve `sys.stdout` is the solver log's."""

    def __init__(self, sense):
        self.protocol = sys.stdout
        self.minimize = sense == "minimize"
        self.last = None
        self.time = 0.0

    def found(self, event):
        value = event.solution.get_objective()
        if value is not None and float(value).is_integer():
            self.report(int(value), event.solve_time)

    def report(self, value, seconds):
        if self.last is not None and (value >= self.last if self.minimize else value <= self.last):
            return
        self.last = value
        self.time = max(self.time, float(seconds or 0.0))
        print(json.dumps({"type": "incumbent", "objective": value, "seconds": self.time}),
              file=self.protocol, flush=True)


def solve(optalcp, request):
    deadline = time.monotonic() + request["execution_timeout"]
    model, outputs = load(optalcp, request["instance"])
    objective = OBJECTIVES[-1][1] if OBJECTIVES else None
    variables = variables_of(optalcp, outputs)
    limit = request["solution_limit"]
    pinned = False
    count = 0
    seen = set()

    while True:
        left = deadline - time.monotonic()
        if left <= 0:
            return finish("timeout")
        # One worker, as for every solver; it must search with FDS: a lone worker of the default preset
        # runs LNS only, which never proves optimality.
        options = {"timeLimit": left, "nbWorkers": 1, "searchType": "FDS", "verifySolutions": True}
        # The first solve of an optimisation runs to its proof; the rest need one solution.
        optimising_first = objective is not None and count == 0
        if not optimising_first:
            options["solutionLimit"] = 1
        incumbents = Incumbents(OBJECTIVES[-1][0]) if optimising_first else None
        with contextlib.redirect_stdout(sys.stderr):
            if incumbents:
                solver = optalcp.Solver()
                solver.on_solution = incumbents.found
                result = asyncio.run(solver.solve(model, options))
            else:
                result = model.solve(options)
        solution = result.solution
        if solution is None:
            if result.proof:
                return finish("unsat" if count == 0 else "complete")
            return finish("timeout", "")
        if optimising_first and not result.proof:
            return finish("timeout", "Candidate optimum was not proven")
        if incumbents:
            proven = whole(result.objective)
            incumbents.report(proven, result.duration)  # the proven optimum ends the incumbents
        values = mapped(outputs, reader(optalcp, solution))
        key = json.dumps(values, sort_keys=True)
        if key not in seen:
            seen.add(key)
            record = {"type": "solution", "values": values}
            if objective is not None:
                # Every solution is at the proven optimum, which is the model's objective value.
                record["objective"] = proven
            emit(record)
            count += 1
            if count >= limit:
                return finish("limit")
        if objective is not None and not pinned:
            # Only assignments at the proven optimum may be enumerated.
            model.enforce(objective == proven)  # the float result.objective is refused
            pinned = True
        if not variables:
            return finish("complete")
        differs = [variable != int(solution.get_value(variable)) for variable in variables]
        clause = differs[0]
        for other in differs[1:]:
            clause = clause.or_(other)
        model.enforce(clause)


def main():
    protocol_stream()
    try:
        request = json.loads((INPUT / "request.json").read_text())
        if request.get("legacy"):
            return finish("unsupported", "Legacy submissions are not supported by optalcp_python")

        def expired(signum, frame):
            raise TimeoutError("Runner execution budget exceeded")

        signal.signal(signal.SIGALRM, expired)
        signal.setitimer(signal.ITIMER_REAL, request["execution_timeout"] + 5)
        import optalcp
        try:
            optalcp.Solver.find_solver()
        except FileNotFoundError:
            return finish("error", "OptalCP solver not found: no OptalCP edition is bound to this run")
        record_objectives(optalcp)
        solve(optalcp, request)
    except TimeoutError:
        finish("timeout")
    except Exception as error:
        import traceback
        traceback.print_exc(file=sys.stderr)
        finish("error", str(error))


if __name__ == "__main__":
    main()
