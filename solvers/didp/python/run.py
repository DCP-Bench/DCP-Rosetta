"""Runner for DIDP (didppy) submissions.

A submission defines create_model(instance) returning (model, decode): a didppy Model and a
function that turns a solution's transitions (a list of didppy.Transition, in order) into the
declared outputs. The runner solves the model with CABS (complete anytime beam search), single
threaded, reports each improving solution as an incumbent, and reports the final solution only
once CABS has proven it optimal. See CONTRACT.md beside this file.
"""
import contextlib
import importlib.util
import json
import numbers
import os
import re
import signal
import sys
import time
from pathlib import Path

sys.path.insert(0, "/opt/runner")
import runtime

# The protocol owns file descriptor 1. didppy's solvers are Rust code that can write to fd 1
# directly (search logs), which no Python-level redirect catches: keep a private copy of the
# real stdout for the protocol and point fd 1 at stderr for everything else.
PROTOCOL = os.fdopen(os.dup(1), "w")
os.dup2(2, 1)
sys.stdout = sys.stderr


def emit(record):
    print(json.dumps(record, allow_nan=False), file=PROTOCOL, flush=True)


runtime.emit = emit


def load(request):
    spec = importlib.util.spec_from_file_location("candidate", "/input/model.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    create_model = getattr(module, "create_model", None)
    if create_model is None:
        raise ValueError("The submission must define create_model(instance)")
    result = create_model(request["instance"])
    if not isinstance(result, tuple) or len(result) != 2:
        raise ValueError("create_model(instance) must return (model, decode)")
    model, decode = result
    import didppy as dp
    if not isinstance(model, dp.Model):
        raise ValueError(f"create_model(instance) must return a didppy.Model first, not {type(model).__name__}")
    if not callable(decode):
        raise ValueError("create_model(instance) must return a callable decode(transitions) second")
    return model, decode


OPERATORS = {"+": "Plus", "*": "Product", "max": "Max", "min": "Min"}


def f_operator(model):
    """The operator CABS must combine a path cost and the dual bound with. CABS is exact only when every
    transition's cost is `x OP state_cost` for one OP; it cannot be told, so read it off the model's own
    YAML dump, where each transition cost is an S-expression (`(+ ... cost)`, `(max cost ...)`, or the
    bare `cost` of a transition that adds nothing)."""
    import didppy as dp
    problem = model.dump_to_str()[1]
    found = set()
    section = None
    for line in problem.splitlines():
        if line and not line[0].isspace():
            section = line.split(":")[0]
            continue
        match = re.match(r"^\s{4}cost:\s*(.*)$", line)
        if section == "transitions" and match:
            expression = match.group(1).strip().strip('"')
            if expression == "cost":
                continue
            head = re.match(r"^\((\S+)", expression)
            if not head or head.group(1) not in OPERATORS or not re.search(r"\bcost\b", expression):
                raise ValueError(f"Unsupported transition cost {expression!r}: write it as x + state_cost(), "
                                 "x * state_cost(), dp.max(x, state_cost()) or dp.min(x, state_cost())")
            found.add(OPERATORS[head.group(1)])
    if len(found) > 1:
        raise ValueError(f"Transition costs mix the operators {sorted(found)}; CABS needs one for all transitions")
    return getattr(dp.FOperator, found.pop() if found else "Plus")


def read(value):
    if isinstance(value, bool):
        return value
    if hasattr(value, "item") and not isinstance(value, (list, tuple)):  # a NumPy scalar
        value = value.item()
    if isinstance(value, bool):
        return value
    if not isinstance(value, numbers.Integral):
        raise ValueError(f"Declared outputs must be integer or Boolean values, not {type(value).__name__} {value!r}")
    return int(value)


def outputs(decode, transitions):
    values = decode(list(transitions))
    if not isinstance(values, dict) or not values:
        raise ValueError("decode(transitions) must return a nonempty dict of declared outputs")
    return runtime.mapped(values, read)


def solve(request):
    start = time.monotonic()
    if request["solution_limit"] != 1:
        return runtime.finish("unsupported", "didppy finds one solution per search; enumeration is not supported")
    import didppy as dp
    model, decode = load(request)
    if model.float_cost:
        return runtime.finish("unsupported", "Use an integer cost: dp.Model(float_cost=False)")
    operator = f_operator(model)
    left = request["execution_timeout"] - (time.monotonic() - start)
    if left <= 0:
        return runtime.finish("timeout")
    with_values = bool(request.get("incumbent_values"))
    solver = dp.CABS(model, f_operator=operator, time_limit=left, quiet=True, threads=1)
    searched = time.monotonic()
    best = None
    while True:
        solution, terminated = solver.search_next()
        improved = solution.cost is not None and (best is None or (solution.cost > best if model.maximize else solution.cost < best))
        if improved and not (terminated and solution.is_optimal and best is None):
            # An improving solution found during the search. The first solution of a search that ends right
            # away proven optimal (every satisfaction model) is no incumbent: nothing improved on it.
            record = {"type": "incumbent", "objective": int(solution.cost), "seconds": time.monotonic() - searched}
            if with_values:
                record["values"] = outputs(decode, solution.transitions)
            emit(record)
        if improved:
            best = solution.cost
        if terminated:
            break
    seconds = time.monotonic() - searched
    if solution.is_infeasible:
        return runtime.finish("unsat", solve_seconds=seconds)
    if solution.cost is None:
        return runtime.finish("timeout", solve_seconds=seconds)
    if not solution.is_optimal:
        return runtime.finish("timeout", "Candidate optimum was not proven", solve_seconds=seconds)
    # didppy recomputes the cost of the transition sequence from the model's own expressions,
    # checking every precondition, state constraint and the base case on the way.
    cost = model.validate_solution(solution.transitions)
    if cost != solution.cost:
        return runtime.finish("error", f"didppy reported cost {solution.cost} but the transitions cost {cost}")
    emit({"type": "solution", "values": outputs(decode, solution.transitions), "objective": int(cost)})
    runtime.finish("limit", solve_seconds=seconds)


def main():
    try:
        request = json.loads(Path("/input/request.json").read_text())

        def timeout_handler(signum, frame):
            raise TimeoutError("Runner execution budget exceeded")

        signal.signal(signal.SIGALRM, timeout_handler)
        signal.setitimer(signal.ITIMER_REAL, request["execution_timeout"])
        solve(request)
    except TimeoutError:
        runtime.finish("timeout")
    except BaseException as error:  # pyo3's PanicException (a Rust panic in didppy) derives from BaseException
        if isinstance(error, (KeyboardInterrupt, SystemExit)):
            raise
        import traceback
        traceback.print_exc(file=sys.stderr)
        runtime.finish("error", f"{type(error).__name__}: {error}".strip())


if __name__ == "__main__":
    main()
