"""Ground a FOX model with GroundFOX, check the proof, and solve it with CaDiCaL 3.0.0.

A model is a Python file with one function (and optionally a second):

    from dcp_fox import structure_block

    def fox(instance):
        n = instance["n"]                                  # prepare the data from the instance
        structure = structure_block({"Val": range(n)})     # the data, as a FOX structure block
        return '''invocabulary { Val/1 } outvocabulary { x/1 } theory { ... }''' + structure

    def output(atoms):     # optional: only when an output is not plain pred(indices..., value)
        return {"x": ...}  # atoms = {out predicate: [tuple of element strings]}, the true ones

The runner passes the instance to `fox`, grounds the text it returns, checks the proof with checkfox,
solves the CNF and reads each declared output back from the out-predicate of the same name: the
0-based index arguments first, the value (a non-negative integer) last, so `queens(i, v)` gives
queens[i] = v. Further solutions come from blocking the current values of the out-atoms.

Standalone use (needs `groundfox` and `checkfox` on PATH and `pip install python-sat`; put this
file next to the model):

    python dcp_fox.py model.py instance.json [--solutions N] [--timeout S] [--check]

where instance.json holds one instance object, or a list of them (the first is used).
"""
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

IDENTIFIER = re.compile(r"[A-Za-z][A-Za-z0-9_'\"-]*\Z")
ATOM = re.compile(r"([A-Za-z][A-Za-z0-9_'\"-]*)(?:\((.*)\))?\Z")


class ModelError(ValueError):
    """Something in the submission (or what it returned) that the runner cannot use."""


def load(path):
    """The model's fox(instance) and its optional output(atoms)."""
    spec = importlib.util.spec_from_file_location("fox_model", str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not callable(getattr(module, "fox", None)):
        raise ModelError("The model must define fox(instance), returning the complete FOX text")
    return module.fox, getattr(module, "output", None)


def element(value, where):
    """A FOX element: a non-negative integer or an identifier (FOX numbers have no sign)."""
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return str(value)
    if isinstance(value, str) and IDENTIFIER.match(value):
        return value
    raise ModelError(f"{where}: {value!r} is not a FOX element (a non-negative integer, or a name "
                     "starting with a letter; give a negative number or a string a name)")


def structure_block(data):
    """The FOX `structure` block of {symbol: iterable of tuples (or of single elements), proposition:
    True/False, "domain": extra elements}. The domain is "domain" plus every element used."""
    if not isinstance(data, dict):
        raise ModelError("structure_block takes a dict {symbol: tuples}")
    domain = dict.fromkeys(element(v, "domain") for v in data.get("domain", ()))
    lines = []
    for name, value in data.items():
        if name == "domain":
            continue
        if not IDENTIFIER.match(str(name)):
            raise ModelError(f"{name!r} is not a symbol name")
        if isinstance(value, bool):
            lines.append(f"    {name} = {'true' if value else 'false'}")
            continue
        if isinstance(value, (str, bytes, int)):
            raise ModelError(f"{name}: give an iterable of tuples, or True/False for a proposition")
        tuples, seen, arity = [], set(), None
        for item in value:
            item = tuple(item) if isinstance(item, (tuple, list)) else (item,)
            if arity not in (None, len(item)):
                raise ModelError(f"{name}: tuples of length {arity} and {len(item)}")
            arity = len(item)
            text = tuple(element(v, name) for v in item)
            domain.update(dict.fromkeys(text))
            if text not in seen:
                seen.add(text)
                tuples.append(text)
        body = " ; ".join("(" + ",".join(t) + ")" if len(t) > 1 else t[0] for t in tuples)
        lines.append(f"    {name} = {{ {body} }}" if body else f"    {name} = {{}}")
    if not domain:
        raise ModelError("The domain is empty: give at least one element")
    return "structure {\n    domain = { " + " ; ".join(domain) + " }\n" + "\n".join(lines) + "\n}\n"


def out_predicates(text):
    """The names in the outvocabulary block of a FOX text."""
    match = re.search(r"outvocabulary\s*\{([^}]*)\}", text)
    if not match:
        raise ModelError("The FOX text has no outvocabulary block")
    block = re.sub(r"//[^\n]*", "", match.group(1))
    return set(re.findall(r"([A-Za-z][A-Za-z0-9_'\"-]*)\s*/\s*\d+", block))


def ground(text, workdir, timeout):
    """Run groundfox; return (CNF path, {atom text: variable}, clause count). The clauses stay in the
    file: only the solver process reads them."""
    workdir = Path(workdir)
    (workdir / "model.fox").write_text(text, encoding="utf-8")
    command = ["groundfox", "-i", str(workdir / "model.fox"), "-o", str(workdir / "model.cnf"),
               "-p", str(workdir / "model.cfx"), "-t", str(workdir / "model_symbols.txt")]
    done = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    if done.returncode != 0:
        message = done.stderr.strip() or done.stdout.strip() or f"exit code {done.returncode}"
        raise ModelError("groundfox: " + message[-2000:])
    clauses = 0
    with open(workdir / "model.cnf") as cnf:
        for line in cnf:
            if line.startswith("p cnf"):
                clauses = int(line.split()[3])
                break
    atoms = {}
    for line in (workdir / "model_symbols.txt").read_text().splitlines():
        parts = line.split(None, 2)
        if len(parts) == 3 and parts[0] == "PRED":
            atoms[parts[2].strip()] = int(parts[1])
    return workdir / "model.cnf", atoms, clauses


def check_proof(workdir, timeout):
    """Run checkfox on the grounding's proof log; return (verdict, message): valid, rejected or error."""
    workdir = Path(workdir)
    done = subprocess.run(["checkfox", "-i", str(workdir / "model.fox"), "-o", str(workdir / "model.cnf"),
                           "-p", str(workdir / "model.cfx")], capture_output=True, text=True, timeout=timeout)
    return {0: "valid", 1: "rejected"}.get(done.returncode, "error"), \
        (done.stderr.strip() or done.stdout.strip())[-1000:]


def out_atoms(atoms, predicates):
    """{predicate: [(variable, argument tuple)]} for the out-predicates in the symbol table."""
    found = {name: [] for name in predicates}
    for text, var in atoms.items():
        match = ATOM.match(text)
        if match and match.group(1) in found:
            found[match.group(1)].append((var, tuple(a.strip() for a in (match.group(2) or "").split(",") if a.strip())))
    return found


def integer(text, where):
    if not text.isdigit():
        raise ModelError(f"{where}: {text} is not a non-negative integer (use an output(atoms) function to decode it)")
    return int(text)


def nest(entries, name):
    """{index tuple: value} -> the value, a list, or a list of lists, indices 0-based and contiguous."""
    if not entries[0][0]:
        return entries[0][1]
    groups = {}
    for indices, value in entries:
        groups.setdefault(indices[0], []).append((indices[1:], value))
    if sorted(groups) != list(range(len(groups))):
        raise ModelError(f"Output {name}: indices must be 0-based and contiguous, got {sorted(groups)}")
    return [nest(groups[i], name) for i in sorted(groups)]


def true_atoms(found, truth):
    """{predicate: [argument tuple]} of the out-atoms true in the SAT model."""
    return {pred: [args for var, args in entries if var in truth] for pred, entries in found.items()}


def read(found, truth, names, hook=None):
    """The declared outputs from the true out-atoms: through output(atoms) when the model has one, else
    each output is its predicate's atoms, indices first and the value last."""
    true = true_atoms(found, truth)
    if hook:
        values = hook(true)
        if not isinstance(values, dict) or set(values) != set(names):
            raise ModelError(f"output(atoms) must return a dict with exactly the outputs {sorted(names)}")
        return values
    values = {}
    for name in names:
        if name not in true:
            raise ModelError(f"Declared output {name} is not an out-predicate of the outvocabulary")
        chosen = {}
        for *indices, value in true[name]:
            key = tuple(integer(i, name) for i in indices)
            if key in chosen:
                raise ModelError(f"Output {name}{list(key)} has two true values: make it exactly one")
            chosen[key] = integer(value, name)
        if not chosen:
            raise ModelError(f"Output {name} has no true atom in the solution")
        values[name] = nest(sorted(chosen.items()), name)
    return values


SOLVER = "cadical300"  # CaDiCaL 3.0.0 from python-sat


def _solver_child(conn, cnf_path, name):
    from pysat.solvers import Solver as PySolver
    solver = PySolver(name=name)
    with open(cnf_path) as cnf:
        for line in cnf:
            if line[:1] in ("c", "p", "%", "\n", ""):
                continue
            literals = [int(x) for x in line.split()]
            if literals and literals[-1] == 0:
                literals.pop()
            solver.add_clause(literals)
    conn.send("ready")
    while True:
        command, payload = conn.recv()
        if command == "solve":
            result = solver.solve()
            conn.send((result, solver.get_model() if result else None))
        elif command == "block":
            solver.add_clause(payload)
        else:
            return


class Solver:
    """An incremental SAT solver (CaDiCaL 3.0.0) in a child process, with blocking over the output atoms.

    python-sat's CaDiCaL ignores interrupt(), so the solver runs in a forked process that is
    killed when the time is up; between calls it keeps its state (incremental solving).
    """

    def __init__(self, cnf_path, name=SOLVER):
        import multiprocessing
        context = multiprocessing.get_context("fork")
        self.conn, child = context.Pipe()
        self.process = context.Process(target=_solver_child, args=(child, str(cnf_path), name), daemon=True)
        self.process.start()
        if self.conn.recv() != "ready":  # the clauses are loaded; the CNF file may now go
            raise RuntimeError("the SAT solver process failed to load the CNF")
        self.model = None

    def solve(self, seconds):
        """True, False, or None when the time ran out (the solver is then gone)."""
        self.conn.send(("solve", None))
        if not self.conn.poll(max(seconds, 0.0)):
            self.close()
            return None
        result, self.model = self.conn.recv()
        return result

    def true_vars(self):
        return {v for v in self.model if v > 0}

    def block(self, truth, variables):
        self.conn.send(("block", [-v if v in truth else v for v in variables]))

    def close(self):
        if self.process.is_alive():
            self.process.kill()
            self.process.join()


def main(argv):
    import argparse
    import time
    parser = argparse.ArgumentParser(description="Ground a FOX model with groundfox and solve it with CaDiCaL 3.0.0.")
    parser.add_argument("model")
    parser.add_argument("instance")
    parser.add_argument("--solutions", type=int, default=1)
    parser.add_argument("--timeout", type=float, default=300)
    parser.add_argument("--check", action="store_true", help="verify the grounding's proof log with checkfox first")
    args = parser.parse_args(argv)
    build, hook = load(args.model)
    instance = json.loads(Path(args.instance).read_text())
    if isinstance(instance, list):
        instance = instance[0]
    text = build(instance)
    predicates = out_predicates(text)
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as work:
        cnf, atoms, _ = ground(text, work, args.timeout)
        if args.check:
            verdict, message = check_proof(work, args.timeout)
            print(f"checkfox: proof {verdict}" + ("" if verdict == "valid" else f": {message}"))
            if verdict != "valid":
                return 1
        found = out_atoms(atoms, predicates)
        variables = sorted({v for entries in found.values() for v, _ in entries})
        solver = Solver(cnf)
        for count in range(args.solutions):
            result = solver.solve(args.timeout - (time.monotonic() - start))
            if result is None:
                print("timeout")
                return 1
            if not result:
                print("unsatisfiable" if count == 0 else "no more solutions")
                return 0
            truth = solver.true_vars()
            shown = hook(true_atoms(found, truth)) if hook else {}
            for name in sorted(predicates) if not hook else ():  # no declared outputs here: show every predicate
                try:
                    shown.update(read(found, truth, [name]))
                except ModelError:  # an auxiliary relation, not one value per index: its true atoms
                    shown[name] = true_atoms(found, truth)[name]
            print(json.dumps(shown))
            solver.block(truth, variables)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
