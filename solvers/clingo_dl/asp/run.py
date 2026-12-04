"""Runner protocol for the clingo_dl_asp integration. Runs inside the image only.

A submission is an ASP program with difference constraints (`&diff { x - y } <= 3.`),
solved by clingo with the clingo-dl theory propagator. It reads the instance the way
clingo_asp does: this runner turns the JSON instance into facts (index positions first,
value last; strings also arrive one character at a time) and grounds them with the
submission.

Declared outputs come back from one of two carriers, chosen per output by what the
model has:
 - shown atoms: `name(index, ..., value)`, exactly as in clingo_asp (an ASP predicate
   cannot start with a capital, so the first letter after any underscores is lowered);
 - difference-logic variables: `&diff { name(index, ...) - 0 } <= ...`, whose value in
   the model's assignment is the output value.

The objective is one of two kinds. A clingo `#minimize` / `#maximize` (one priority
level) is optimised by clingo itself. A difference-logic variable is declared with the
fact `minimize_variable(V).` or `maximize_variable(V).`; clingo-dl's Python module has
no optimisation of its own (the `clingo-dl` binary does it in its application layer,
which a Python runner does not get), so this runner tightens a retractable bound on V
between solve calls until no better assignment exists.

To return more than one solution, the runner solves once more after each reported
solution, with a nogood over that solution's declared outputs (the atoms of the
output predicates and the values of the output variables), until the limit is reached
or the model has no further distinct solution. At the optimum the objective is pinned.
"""
import json
from pathlib import Path
import re
import signal
import sys
import time

sys.path.insert(0, "/opt/runner")
from runtime import emit  # noqa: E402
from runtime import finish as runtime_finish  # noqa: E402

import clingo  # noqa: E402
import clingo.ast  # noqa: E402
from clingodl import ClingoDLTheory  # noqa: E402
STARTED = time.monotonic()  # the runner's own clock (benchmarking): read_seconds and main_seconds count from here

INPUT = Path("/input")

# Seconds spent building the model (the instance facts and the program, added and
# grounded), and from STARTED until the request was read, for benchmarking.
BUILD_SECONDS = 0.0
READ_SECONDS = 0.0


def finish(status, detail="", **metadata):
    runtime_finish(status, detail, build_seconds=BUILD_SECONDS, read_seconds=READ_SECONDS,
                   main_seconds=time.monotonic() - STARTED, **metadata)


MESSAGES = []  # clingo's own warnings and errors, which its exceptions leave out


def log(code, message):
    MESSAGES.append(message.strip())
    print(message, file=sys.stderr)


class Stop(Exception):
    """The search ended with this final status."""

    def __init__(self, status, detail=""):
        super().__init__(detail)
        self.status, self.detail = status, detail


def predicate(key):
    """An instance field or output name as an ASP predicate name.

    ASP reads a leading capital as a variable, and several problems use fields
    like `N`, so the first character is lowered. clingo also reads `_SHIP` as a
    variable, so leading underscores are kept and the first character after them
    is lowered instead: `_SHIP` becomes `_sHIP`. A collision is refused rather
    than silently merged.
    """
    if not key or not key.replace("_", "").isalnum():
        raise ValueError(f"Instance field {key!r} is not usable as an ASP predicate name")
    lead = len(key) - len(key.lstrip("_"))
    return key[:lead] + key[lead].lower() + key[lead + 1:]


INT32 = 2 ** 31


def term(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        if not -INT32 <= value < INT32:
            raise ValueError(f"Instance value {value} does not fit in 32 bits; clingo would silently wrap it")
        return str(value)
    if isinstance(value, str):
        return json.dumps(value)
    raise ValueError(f"Instance values must be integers, Booleans or strings; got {value!r}")


CHARACTERS = "_char"


def facts(instance):
    """The instance as ground facts: name(index, ..., value).

    Every string value also gives one fact per character,
    name_char(index, ..., position, "c"), with 0-based positions. The character
    predicate of one field must not be the predicate of another; that is refused.
    """
    lines, names, spelled = [], {}, {}
    for key, value in instance.items():
        name = predicate(key)
        if name in names:
            raise ValueError(f"Instance fields {names[name]!r} and {key!r} collide as {name!r}")
        names[name] = key

        def walk(current, indices):
            if isinstance(current, dict):
                raise ValueError("Nested objects in instances are not supported")
            if isinstance(current, list):
                for position, item in enumerate(current):
                    walk(item, indices + [str(position)])
            else:
                lines.append(f"{name}({','.join(indices + [term(current)])}).")
                if isinstance(current, str):
                    spelled[name + CHARACTERS] = key
                    for position, character in enumerate(current):
                        arguments = indices + [str(position), term(character)]
                        lines.append(f"{name}{CHARACTERS}({','.join(arguments)}).")

        walk(value, [])
    for name, key in spelled.items():
        if name in names:
            raise ValueError(f"The characters of instance field {key!r} would be {name!r}, "
                             f"the predicate of instance field {names[name]!r}")
    return "\n".join(lines)


def check_literals(program):
    """clingo wraps an integer literal beyond 32 bits without a word (30000000002 reads as -64771070)."""
    for literal in re.findall(r"(?<![\w.])\d{10,}(?![\w.])", program):
        if int(literal) >= INT32:
            raise ValueError(f"Integer literal {literal} does not fit in 32 bits; clingo would silently wrap it")


def value_of(symbol):
    if symbol.type == clingo.SymbolType.Number:
        return symbol.number
    text = str(symbol)
    if text in ("true", "false"):
        return text == "true"
    raise ValueError(f"Declared outputs must be integers or true/false; got {text}")


def nest(entries, name):
    """Rebuild a nested list from (index tuple, value) pairs."""
    if not entries[0][0]:
        if len(entries) != 1:
            raise ValueError(f"Output {name} has several values but no index")
        return entries[0][1]
    groups = {}
    for indices, value in entries:
        groups.setdefault(indices[0], []).append((indices[1:], value))
    order = sorted(groups)
    if order != list(range(len(order))):
        raise ValueError(f"Output {name} indices must be 0-based and contiguous, got {order}")
    return [nest(groups[position], name) for position in order]


def declared_names(outputs):
    """Map each declared output key to the predicate or variable name that carries it."""
    wanted = {}
    for key in outputs or []:
        name = predicate(key)
        if name in wanted:
            raise ValueError(f"Declared outputs {wanted[name]!r} and {key!r} collide as {name!r}")
        wanted[name] = key
    return wanted


def objective_sign(program):
    """How a one-level clingo cost reads as the program's objective value: 1 when every optimisation
    statement is a `#minimize` (or weak constraint), -1 when every one is a `#maximize`, None when they mix
    or cannot be told. clingo stores `#maximize { w }` as the cost -w, and its syntax tree is the same as
    `#minimize { -w }`'s, so the program is parsed twice, once with `#maximize` spelled `#minimize`: a
    statement that changes came from a `#maximize`. Only for the objectives the runner reports.
    """
    def statements(text):
        found = []
        clingo.ast.parse_string(text, lambda s: found.append(str(s))
                                if s.ast_type == clingo.ast.ASTType.Minimize else None)
        return found
    try:
        plain = statements(program)
        renamed = statements(program.replace("#maximize", "#minimize").replace("#maximise", "#minimize"))
    except Exception:
        return None
    if not plain or len(plain) != len(renamed):
        return None
    changed = [a != b for a, b in zip(plain, renamed)]
    return -1 if all(changed) else (None if any(changed) else 1)


# Retractable bounds on a difference-logic variable, grounded once per bound. The theory atoms of a
# program part grounded later must go through the theory's rewriting like the submission itself.
BOUNDS = """
#program bound_ub(v,b).
#external bound_ub(v,b).
&diff { v - 0 } <= b :- bound_ub(v,b).
#program bound_lb(v,b).
#external bound_lb(v,b).
&diff { 0 - v } <= -b :- bound_lb(v,b).
"""


class Search:
    """One solving session: the control with its theory, and the loop over solutions."""

    def __init__(self, program, instance, outputs, deadline):
        global BUILD_SECONDS
        building = time.monotonic()
        self.deadline = deadline
        self.wanted = declared_names(outputs)
        self.sign = objective_sign(program)
        self.theory = ClingoDLTheory()
        self.control = clingo.Control(["0"], logger=log)
        self.theory.register(self.control)
        check_literals(program)
        self.add(facts(instance))
        self.add(program + "\n" + BOUNDS)  # its own text, so the line numbers of errors are the program's
        self.control.ground([("base", [])])
        self.objective = self.objective_variable()
        self.blocked = 0
        self.grounded, self.bounds = set(), set()  # bounds grounded; bounds whose external is true
        BUILD_SECONDS = time.monotonic() - building
        self.search_start = time.monotonic()

    def add(self, text):
        with clingo.ast.ProgramBuilder(self.control) as builder:
            clingo.ast.parse_string(text, lambda statement: self.theory.rewrite_ast(statement, builder.add), logger=log)

    def objective_variable(self):
        """The difference-logic variable to optimise, as (direction, symbol), or None."""
        found = []
        for name, direction in (("minimize_variable", "min"), ("maximize_variable", "max")):
            for atom in self.control.symbolic_atoms.by_signature(name, 1):
                if atom.is_fact:
                    found.append((direction, atom.symbol.arguments[0]))
        if len(found) > 1:
            raise ValueError("The program declares several objective variables: "
                             + ", ".join(f"{d}imize {s}" for d, s in found))
        return found[0] if found else None

    def assume(self, kind, variable, bound):
        """Make `variable <= bound` (kind ub) or `variable >= bound` (kind lb) hold, instead of the previous
        bound of that kind."""
        for key in [k for k in self.bounds if k[0] == kind]:
            self.control.assign_external(clingo.Function(f"bound_{kind}", [key[1], clingo.Number(key[2])]), False)
            self.bounds.remove(key)
        part, arguments = f"bound_{kind}", [variable, clingo.Number(bound)]
        if (kind, variable, bound) not in self.grounded:
            self.control.ground([(part, arguments)])
            self.grounded.add((kind, variable, bound))
        self.control.assign_external(clingo.Function(part, arguments), True)
        self.bounds.add((kind, variable, bound))

    def dl_values(self, model):
        found = {}
        for symbol, value in self.theory.assignment(model.thread_id):
            if symbol.type != clingo.SymbolType.Function or not symbol.name:
                continue
            if all(a.type == clingo.SymbolType.Number for a in symbol.arguments):
                found.setdefault(symbol.name, []).append((tuple(a.number for a in symbol.arguments), value))
        return found

    def outputs_of(self, model):
        """The declared outputs of the current model, and the nogood literals that pin them."""
        shown = {}
        for symbol in model.symbols(shown=True):
            if symbol.name in self.wanted:
                arguments = symbol.arguments
                if not arguments:
                    raise ValueError(f"Declared output {self.wanted[symbol.name]!r} is shown as {symbol}, "
                                     "which has no index or value")
                shown.setdefault(symbol.name, []).append(
                    (tuple(a.number for a in arguments[:-1]), value_of(arguments[-1]), str(symbol)))
        variables = self.dl_values(model)
        values, literals = {}, []
        for name, key in self.wanted.items():
            atoms, assigned = shown.get(name), variables.get(name)
            if atoms and assigned:
                raise ValueError(f"Declared output {key!r} is both a shown atom {name}/N and a difference-logic "
                                 "variable; use one carrier")
            if not atoms and not assigned:
                raise ValueError(f"The program shows no {name}/N atoms and has no difference-logic variable "
                                 f"{name}(...) for declared output {key!r}")
            if atoms:
                entries = [(i, v) for i, v, _ in atoms]
                literals += [text for _, _, text in atoms]
            else:
                entries = assigned
                for indices, value in assigned:
                    variable = f"{name}({','.join(map(str, indices))})" if indices else name
                    literals.append(f"&diff {{ {variable} - 0 }} = {value}")
            width = len(entries[0][0])
            if any(len(indices) != width for indices, _ in entries):
                raise ValueError(f"Output {key!r} mixes arities")
            values[key] = nest(entries, key)
        return values, literals

    def solve(self, on_model):
        """Run one solve call, handing each model to on_model while it is current. Stops at the first model
        for which on_model returns False; raises Stop when the budget runs out."""
        self.theory.prepare(self.control)
        with self.control.solve(yield_=True, async_=True, on_model=self.theory.on_model) as handle:
            while True:
                left = self.deadline - time.monotonic()
                if left <= 0 or not handle.wait(left):
                    handle.cancel()
                    raise Stop("timeout")
                model = handle.model()
                if model is None:
                    return
                if on_model(model) is False:
                    handle.cancel()
                    return
                handle.resume()

    def report(self, raw):
        """A raw objective, clingo's cost or a variable's value, as the problem's objective value."""
        return raw if self.objective else self.sign * raw

    def optimum(self):
        """Prove the optimum and return (raw objective, values, literals) of an optimal model, or None when
        there is no model. A problem without an objective returns its first model, with raw objective None.
        Reports each improving model as an incumbent; raises Stop on a timeout before the proof."""
        if self.objective:
            return self.optimum_variable(*self.objective)
        best = []

        def on_model(model):
            if not model.cost:
                best[:] = [(None, *self.outputs_of(model))]
                return False
            if len(model.cost) != 1 or self.sign is None:
                raise Stop("error", "The objective must be one priority level stated with #minimize (or weak "
                                    "constraints) only or #maximize only, so that its value is the problem's "
                                    f"objective; clingo reports the cost {list(model.cost)}")
            best[:] = [(model.cost[0], *self.outputs_of(model))]
            emit({"type": "incumbent", "objective": self.report(model.cost[0]),
                  "seconds": time.monotonic() - self.search_start})

        self.solve(on_model)  # in optimisation mode the search ends when the last model is proven optimal
        return best[0] if best else None

    def optimum_variable(self, direction, variable):
        best = None
        while True:
            found = []

            def on_model(model):
                if model.cost:
                    raise Stop("error", "The program has both a #minimize/#maximize and an objective variable; "
                                        "state one objective")
                index = self.theory.lookup_symbol(variable)
                if index is None or not self.theory.has_value(model.thread_id, index):
                    raise Stop("error", f"The objective variable {variable} occurs in no &diff constraint, "
                                        "so it has no value")
                value = self.theory.get_value(model.thread_id, index)
                if not isinstance(value, int):
                    raise Stop("error", f"The objective variable {variable} has the value {value}; "
                                        "only integers are supported")
                found.append((value, *self.outputs_of(model)))
                return False

            self.solve(on_model)
            if not found:
                return best
            best = found[0]
            emit({"type": "incumbent", "objective": best[0], "seconds": time.monotonic() - self.search_start})
            if direction == "min":
                self.assume("ub", variable, best[0] - 1)
            else:
                self.assume("lb", variable, best[0] + 1)

    def pin(self, raw):
        """Keep only models with the optimal objective."""
        if self.objective:
            self.assume("ub", self.objective[1], raw)
            self.assume("lb", self.objective[1], raw)
        elif raw is not None:
            self.control.configuration.solve.opt_mode = f"enum,{raw}"

    def next_solution(self, literals):
        """Rule out the given solution and find another: (raw objective, values, literals), or None when
        the model has no further solution."""
        self.blocked += 1
        part = f"block{self.blocked}"
        self.add(f"#program {part}.\n:- {', '.join(literals)}.")
        self.control.ground([(part, [])])
        found = []

        def on_model(model):
            found.append((model.cost[0] if model.cost else None, *self.outputs_of(model)))
            return False

        self.solve(on_model)
        return found[0] if found else None


def solve(request):
    deadline = time.monotonic() + request["execution_timeout"]
    program = (INPUT / "model.lp").read_text(encoding="utf-8")
    search = Search(program, request["instance"], request.get("outputs"), deadline)
    solution = search.optimum()
    if solution is None:
        return finish("unsat")
    optimum = solution[0]
    search.pin(optimum)
    emitted = set()
    while solution is not None:
        _, values, literals = solution
        raw = optimum  # every later solution is pinned to it
        key = json.dumps(values, sort_keys=True)
        if key not in emitted:
            emitted.add(key)
            record = {"type": "solution", "values": values}
            if raw is not None:
                record["objective"] = search.report(raw)
            emit(record)
            if len(emitted) >= request["solution_limit"]:
                return finish("limit")
        solution = search.next_solution(literals)
    finish("complete")


def main():
    try:
        global READ_SECONDS
        request = json.loads((INPUT / "request.json").read_text())
        READ_SECONDS = time.monotonic() - STARTED
        if request.get("legacy"):
            return finish("unsupported", "Legacy submissions are not supported by clingo_dl_asp")

        def expired(signum, frame):
            raise TimeoutError("Runner execution budget exceeded")

        signal.signal(signal.SIGALRM, expired)
        signal.setitimer(signal.ITIMER_REAL, request["execution_timeout"] + 5)
        solve(request)
    except Stop as stop:
        finish(stop.status, stop.detail)
    except TimeoutError:
        finish("timeout")
    except Exception as error:
        import traceback
        traceback.print_exc(file=sys.stderr)
        errors = [m for m in MESSAGES if "error" in m]
        finish("error", "\n".join(errors) + "\n" + str(error) if errors else str(error))


if __name__ == "__main__":
    main()
