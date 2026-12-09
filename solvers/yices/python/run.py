"""Runner protocol for the yices_python integration. Runs inside the image only.

A submission defines `create_model(instance)` returning `(context, outputs)`: context is a
`yices.Context` with the constraints asserted, outputs the declared outputs as Yices terms.
Models retained before 2026-12-09 define `build(instance)` returning `(formulas, outputs)`,
with an optional module-level `LOGIC`; that form is still accepted.

Yices has no optimiser in its API, so this integration is satisfaction-only: it takes no
objective. The runner checks the returned context and enumerates distinct declared outputs
with no-goods.
"""
import contextlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import sys
import time

sys.path.insert(0, "/opt/runner")
from runtime import emit, flatten, mapped  # noqa: E402
from runtime import finish as runtime_finish  # noqa: E402

from yices import Config, Context, Model, Status, Terms, YicesException  # noqa: E402
STARTED = time.monotonic()  # the runner's own clock (benchmarking): read_seconds and main_seconds count from here

INPUT = Path("/input")
# The protocol owns the real stdout; fd 1 is pointed at stderr for the whole run, so
# that C-level prints from libyices and prints from the submission cannot corrupt it.
# runtime's emit prints to sys.stdout, so that is the protocol stream.
PROTOCOL = os.fdopen(os.dup(1), "w")
os.dup2(2, 1)
sys.stdout = PROTOCOL


def is_constant(leaf):
    return isinstance(leaf, bool)


def check_term(term, what, kinds):
    """Fail early, with a message that names the problem, on a value that is not a term."""
    if isinstance(term, bool) and kinds == "bool":
        raise ValueError(f"{what} is a Python bool, not a Boolean Yices term; Python comparisons "
                         "such as x > 3 do not build terms, use Terms.arith_gt_atom and friends")
    if isinstance(term, bool) or not isinstance(term, int):
        raise ValueError(f"{what} must be a Yices term (an int handle), got {type(term).__name__} "
                         f"{term!r}; build constants with Terms.integer / Terms.true()")
    if kinds == "bool" and not Terms.is_bool(term):
        raise ValueError(f"{what} must be a Boolean term; Python comparisons such as x > 3 do "
                         "not build terms, use Terms.arith_gt_atom and friends")
    if kinds == "leaf" and not (Terms.is_bool(term) or Terms.is_int(term)):
        raise ValueError(f"{what} must be an integer or Boolean term; no coercion from reals "
                         "or other types")


def load(instance):
    """Import the submission and return (context, outputs). The file is loaded as module
    "candidate", so its `if __name__ == "__main__":` run block never runs."""
    spec = importlib.util.spec_from_file_location("candidate", str(INPUT / "model.py"))
    module = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(sys.stderr):
        spec.loader.exec_module(module)
        create_model = getattr(module, "create_model", None) or module.build
        returned = create_model(instance)
    if not isinstance(returned, tuple) or len(returned) != 2:
        raise ValueError("create_model(instance) must return (context, outputs); yices_python "
                         "is satisfaction-only and takes no objective")
    constraints, outputs = returned
    if not isinstance(outputs, dict) or not outputs:
        raise ValueError("create_model(instance) must return a nonempty output dictionary")
    for leaf in flatten(outputs):
        if not is_constant(leaf):
            check_term(leaf, "an output leaf", "leaf")
    if isinstance(constraints, Context):
        return constraints, outputs
    return context_of(constraints, getattr(module, "LOGIC", None)), outputs


def context_of(formulas, logic):
    """The retained form: a context over a list of formulas, in the module's LOGIC (or the default)."""
    if isinstance(formulas, int) and not isinstance(formulas, bool):
        formulas = [formulas]
    if not isinstance(formulas, (list, tuple)):
        raise ValueError("create_model(instance) must return a yices.Context (or, in the retained "
                         "build form, a list of Boolean Yices terms) as its first value")
    for index, formula in enumerate(formulas):
        check_term(formula, f"formulas[{index}]", "bool")
    if logic is not None and not isinstance(logic, str):
        raise ValueError("LOGIC must be a string such as 'QF_NIA'")
    if logic is None:
        context = Context()
    else:
        config = Config()
        config.default_config_for_logic(logic)
        context = Context(config)
        config.dispose()
    if formulas:
        context.assert_formulas(list(formulas))
    return context


def check(context, deadline):
    """One check under the time left: (status, None), or (None, (status, detail))."""
    left = deadline - time.monotonic()
    if left <= 0:
        return None, ("timeout", "")
    status = context.check_context(timeout=left)
    if status in (Status.SAT, Status.UNSAT):
        return status, None
    if status == Status.INTERRUPTED:
        return None, ("timeout", "")
    if status == Status.UNKNOWN:
        if time.monotonic() >= deadline:
            return None, ("timeout", "")
        return None, ("error", "yices returned unknown")
    return None, ("error", f"yices returned status {status}")


def number(model, term):
    """Read an integer or Boolean value; anything else is a loud error."""
    value = model.get_value(term)
    if isinstance(value, (bool, int)):
        return value
    raise ValueError("Declared outputs must be integer or Boolean values that fit in 64 bits; "
                     f"got {value!r} for term {term}")


def read(leaf, model):
    return leaf if is_constant(leaf) else number(model, leaf)


def blocking(leaves, values):
    """Forbid this exact assignment of the declared outputs."""
    literals = []
    for leaf, value in zip(leaves, values):
        if Terms.is_bool(leaf):
            literals.append(Terms.ynot(leaf) if value else leaf)
        else:
            literals.append(Terms.arith_neq_atom(leaf, Terms.integer(value)))
    # With only constant outputs there is a single possible assignment.
    return Terms.yor(literals) if literals else Terms.false()


# Seconds the submission took to build the model (its Yices terms and context), and from
# STARTED until the request was read, for benchmarking.
BUILD_SECONDS = 0.0
READ_SECONDS = 0.0


def finish(status, detail="", **metadata):
    runtime_finish(status, detail, build_seconds=BUILD_SECONDS, read_seconds=READ_SECONDS,
                   main_seconds=time.monotonic() - STARTED, **metadata)


def solve(request):
    global BUILD_SECONDS
    deadline = time.monotonic() + request["execution_timeout"]
    building = time.monotonic()
    context, outputs = load(request["instance"])
    BUILD_SECONDS = time.monotonic() - building
    leaves = list(dict.fromkeys(leaf for leaf in flatten(outputs) if not is_constant(leaf)))

    seen = set()
    count = 0
    while count < request["solution_limit"]:
        status, failure = check(context, deadline)
        if failure is not None:
            return finish(failure[0], failure[1])
        if status == Status.UNSAT:
            return finish("complete" if count else "unsat")
        model = Model.from_context(context, 1)
        try:
            values = [number(model, leaf) for leaf in leaves]
            solution = mapped(outputs, lambda leaf: read(leaf, model))
        finally:
            model.dispose()
        key = tuple(values)
        if key not in seen:
            seen.add(key)
            emit({"type": "solution", "values": solution})
            count += 1
            if count == request["solution_limit"]:
                break
        context.assert_formula(blocking(leaves, values))
    finish("limit")


def main():
    try:
        global READ_SECONDS
        request = json.loads((INPUT / "request.json").read_text())
        READ_SECONDS = time.monotonic() - STARTED
        if request.get("legacy"):
            return finish("unsupported", "Legacy submissions are not supported by yices_python")

        def expired(signum, frame):
            raise TimeoutError("Runner execution budget exceeded")

        signal.signal(signal.SIGALRM, expired)
        signal.setitimer(signal.ITIMER_REAL, request["execution_timeout"] + 5)
        solve(request)
    except TimeoutError:
        finish("timeout")
    except Exception as error:
        import traceback
        traceback.print_exc(file=sys.stderr)
        finish("error", str(error) if isinstance(error, (ValueError, YicesException))
               else f"{type(error).__name__}: {error}")


if __name__ == "__main__":
    main()
