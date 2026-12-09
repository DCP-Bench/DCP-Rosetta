"""Runner protocol for the cpoptimizer_python integration. Runs inside the image only.

A submission defines `build(instance)` returning `(model, outputs)`, where `model`
is a `docplex.cp.model.CpoModel` and `outputs` maps declared names to CP Optimizer
integer variables (or Python integers and Booleans), possibly nested in lists.
Its own `minimize` or `maximize` call says whether this is an optimization.

The solver is the CP Optimizer executable, run by docplex.cp as a subprocess:
the Community Edition `cpoptimizer` on PATH, or, where a machine binds a CPLEX
Optimization Studio install, the executable named by DCP_CPOPTIMIZER_EXEC.

Enumeration: CP Optimizer returns one solution per solve, so each further solution
rebuilds the model from `build(instance)` (deterministic, so the same variables come
back in the same order), pins the objective to the proven optimum, and forbids every
output assignment already emitted with a no-good over the declared integer variables.
Outputs that are not variables are constants and cannot change, so they are never cut.

Objectives (protocol 2): each solution of an optimisation carries the model's objective
value, which docplex.cp reports in the model's own terms (its constant and direction).
During the first solve of an optimisation a CP Optimizer callback reports each improving
solution's objective as an `incumbent`; once the optimum is proven, it is reported as the
last incumbent if it was not already.
"""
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
from runtime import emit, finish  # noqa: E402

from docplex.cp.config import context  # noqa: E402
from docplex.cp.expression import CpoIntVar  # noqa: E402
from docplex.cp.model import CpoModel  # noqa: E402
from docplex.cp.modeler import logical_or  # noqa: E402
from docplex.cp.solver.cpo_callback import CpoCallback  # noqa: E402
from docplex.cp.solver.solver import CpoSolver  # noqa: E402
from docplex.cp.solution import (  # noqa: E402
    SOLVE_STATUS_FEASIBLE, SOLVE_STATUS_INFEASIBLE, SOLVE_STATUS_OPTIMAL, SOLVE_STATUS_UNKNOWN)

INPUT = Path("/input")
STUDIO_EXEC = "DCP_CPOPTIMIZER_EXEC"
# The Community Edition's message for a model beyond its size: "... Community Edition solves
# problems with search spaces up to 2^1000." Reported as unsupported, not as a fault.
COMMUNITY_LIMIT = "Community Edition"


class SizeLimit(Exception):
    """The solver refused the model's size: unsupported, not an error in the model."""


def protocol_stream():
    """Give the JSONL protocol its own copy of fd 1 and send fd 1 to stderr."""
    protocol = os.dup(1)
    os.dup2(2, 1)
    sys.stdout = os.fdopen(protocol, "w", buffering=1)


def configure():
    """The settings that decide what a verdict means; they override the submission's."""
    executable = os.environ.get(STUDIO_EXEC)
    if executable:
        context.solver.local.execfile = executable
    context.solver.agent = "local"
    context.params.Workers = 1


def load(instance):
    spec = importlib.util.spec_from_file_location("candidate", str(INPUT / "model.py"))
    module = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(sys.stderr):
        spec.loader.exec_module(module)
        returned = module.build(instance)
    if not isinstance(returned, tuple) or len(returned) != 2:
        raise ValueError("build(instance) must return (model, outputs)")
    model, outputs = returned
    if not isinstance(model, CpoModel):
        raise ValueError("build(instance) must return a docplex.cp.model.CpoModel")
    if not isinstance(outputs, dict) or not outputs:
        raise ValueError("build(instance) must return a nonempty output dictionary")
    # CP Optimizer leaves a variable that no constraint mentions out of its solution, so a trivial
    # bound keeps every declared output variable in the model (and its domain in the enumeration).
    for value in leaves(outputs):
        if isinstance(value, CpoIntVar):
            model.add(value >= value.get_domain_min())
    return model, outputs


def leaves(value):
    """Every declared output value, flattened."""
    if isinstance(value, dict):
        return [x for v in value.values() for x in leaves(v)]
    if isinstance(value, (list, tuple)):
        return [x for v in value for x in leaves(v)]
    return [value]


def read(value, solution):
    """One declared output value as a protocol value: an integer or a Boolean."""
    if isinstance(value, bool):
        return value
    if isinstance(value, numbers.Integral):
        return int(value)
    if isinstance(value, CpoIntVar):
        # The solution reports named variables only; an unnamed one has no value to read.
        if not value.name:
            raise ValueError("Declared output variables must be named (integer_var(..., name=...))")
        return int(solution.get_value(value))
    raise ValueError("Declared outputs must be integer variables, integers or Booleans; "
                     f"got {type(value).__name__} (write the expression as its own variable)")


def resolved(value, solution):
    """The declared outputs with every leaf replaced by its protocol value."""
    if isinstance(value, dict):
        return {k: resolved(v, solution) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [resolved(v, solution) for v in value]
    return read(value, solution)


class Incumbents(CpoCallback):
    """Reports the improving solutions of the optimisation solve as incumbents.

    CP Optimizer calls it with the event "Solution" for each solution it finds while it
    searches; the objective it carries is the model's own, with its constant and direction.
    Each integral value better than the last one reported goes to the protocol stream,
    which solve() leaves redirected to stderr, with the seconds since the solve started.
    """

    def __init__(self, model):
        super().__init__()
        self.protocol = sys.stdout
        self.minimize = model.get_objective().operation.cpo_name.startswith("minimize")
        self.last = None
        self.start = time.monotonic()

    def invoke(self, solver, event, sres):
        if event == "Solution" and sres.is_solution():
            self.report(sres.get_objective_values()[0])

    def report(self, value):
        if value is None or not integral(value):
            return
        rounded = int(round(value))
        if self.last is not None and (rounded >= self.last if self.minimize else rounded <= self.last):
            return
        self.last = rounded
        print(json.dumps({"type": "incumbent", "objective": rounded, "seconds": time.monotonic() - self.start}),
              file=self.protocol, flush=True)


def solve_once(model, deadline, incumbents=False):
    """Solve inside the remaining budget; return (solution, verdict). With `incumbents`,
    the optimisation solve's improving solutions are reported as found."""
    left = deadline - time.monotonic()
    if left <= 0:
        return None, "timeout"
    context.params.TimeLimit = left
    follower = Incumbents(model) if incumbents else None
    with contextlib.redirect_stdout(sys.stderr):
        try:
            solver = CpoSolver(model)
            if follower:
                solver.add_callback(follower)
            solution = solver.solve()
        except Exception as error:
            # The Community Edition refuses a model whose search space exceeds its limit.
            if COMMUNITY_LIMIT in str(error):
                raise SizeLimit(str(error)) from error
            raise
    status = solution.get_solve_status()
    if status == SOLVE_STATUS_INFEASIBLE:
        return None, "infeasible"
    if solution.is_solution():
        if status == SOLVE_STATUS_OPTIMAL or model.get_objective() is None:
            if follower:
                follower.report(solution.get_objective_value())  # the proven optimum ends the incumbents
            return solution, "solved"
        return solution, "feasible"  # an incumbent CP Optimizer did not prove
    if status in (SOLVE_STATUS_UNKNOWN, SOLVE_STATUS_FEASIBLE):
        return None, "timeout"
    return None, f"status {status}"


def integral(value):
    return float(value).is_integer()


def forbid(model, outputs, values):
    """Forbid the assignment `values` (the protocol values of `outputs`) in `model`."""
    pairs = []
    for declared, value in zip(leaves(outputs), values):
        if isinstance(declared, CpoIntVar):
            pairs.append((declared, value))
    if not pairs:
        return False
    differs = [variable != value for variable, value in pairs]
    expression = differs[0]
    for other in differs[1:]:
        expression = logical_or(expression, other)
    model.add(expression)
    return True


def flatten(value):
    """The protocol values of the declared outputs, in leaf order."""
    if isinstance(value, dict):
        return [x for v in value.values() for x in flatten(v)]
    if isinstance(value, list):
        return [x for v in value for x in flatten(v)]
    return [value]


def solve(request):
    deadline = time.monotonic() + request["execution_timeout"]
    configure()
    instance = request["instance"]
    model, outputs = load(instance)
    optimizing = model.get_objective() is not None
    limit = request["solution_limit"]
    best = None
    emitted = []
    seen, count = set(), 0

    while True:
        if emitted or best is not None:
            # A fresh build: the same variables in the same order, with the objective
            # pinned to the optimum and every emitted assignment forbidden.
            model, outputs = load(instance)
            if best is not None:
                objective = model.get_objective().children[0]
                model.add(objective == best)
            for values in emitted:
                if not forbid(model, outputs, values):
                    return finish("complete")
        solution, verdict = solve_once(model, deadline, incumbents=optimizing and best is None)
        if verdict == "infeasible":
            return finish("complete") if emitted else finish("unsat")
        if verdict == "timeout":
            return finish("timeout", "Candidate optimum was not proven" if optimizing and best is None else "")
        if verdict not in ("solved", "feasible"):
            return finish("error", f"CP Optimizer stopped with {verdict}")
        if optimizing and best is None:
            if verdict != "solved":
                return finish("timeout", "Candidate optimum was not proven")
            value = solution.get_objective_value()
            if not integral(value):
                return finish("unsupported", "The objective is not integral")
            best = int(round(value))
        values = resolved(outputs, solution)
        # The next round forbids this assignment, so a repeat is never emitted twice.
        emitted.append(flatten(values))
        key = json.dumps(values, sort_keys=True)
        if key in seen:
            continue
        seen.add(key)
        record = {"type": "solution", "values": values}
        if optimizing:
            record["objective"] = int(round(solution.get_objective_value()))
        emit(record)
        count += 1
        if count >= limit:
            return finish("limit")


def main():
    protocol_stream()
    try:
        request = json.loads((INPUT / "request.json").read_text())
        if request.get("legacy"):
            return finish("unsupported", "Legacy submissions are not supported by cpoptimizer_python")

        def expired(signum, frame):
            raise TimeoutError("Runner execution budget exceeded")

        signal.signal(signal.SIGALRM, expired)
        signal.setitimer(signal.ITIMER_REAL, request["execution_timeout"] + 5)
        solve(request)
    except TimeoutError:
        finish("timeout")
    except SizeLimit as error:
        finish("unsupported", f"The model is beyond the CP Optimizer Community Edition size limit: {error}")
    except Exception as error:
        import traceback
        traceback.print_exc(file=sys.stderr)
        finish("error", str(error))


if __name__ == "__main__":
    main()
