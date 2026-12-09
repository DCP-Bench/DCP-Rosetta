from clingo import Control
from clingo.ast import parse_string, ProgramBuilder
from clingodl import ClingoDLTheory

def attempt(label, fn):
    try:
        print(label, "->", fn())
    except Exception as e:
        print(label, "-> ERR", type(e).__name__, str(e).splitlines()[0][:150])

def a():
    thy = ClingoDLTheory(); ctl = Control(["1"]); thy.register(ctl)
    ctl.add("base", [], "&diff { x } >= 1.")
    ctl.ground([("base", [])]); thy.prepare(ctl)
    with ctl.solve(yield_=True, on_model=thy.on_model) as h:
        return [[(str(k), v) for k, v in thy.assignment(m.thread_id)] for m in h]
attempt("ctl.add without rewrite", a)

def b():
    thy = ClingoDLTheory(); ctl = Control(["1"]); thy.register(ctl)
    with ProgramBuilder(ctl) as bld: parse_string("&diff { x } >= 1.", lambda s: thy.rewrite_ast(s, bld.add))
    ctl.ground([("base", [])]); thy.prepare(ctl)
    with ctl.solve(yield_=True) as h:   # no on_model
        return [[(str(k), v) for k, v in thy.assignment(m.thread_id)] for m in h]
attempt("no on_model", b)

def c():
    thy = ClingoDLTheory(); ctl = Control(["1"]); thy.register(ctl)
    with ProgramBuilder(ctl) as bld: parse_string("&diff { x } >= 1.", lambda s: thy.rewrite_ast(s, bld.add))
    ctl.ground([("base", [])])
    with ctl.solve(yield_=True, on_model=thy.on_model) as h:   # no prepare
        return [[(str(k), v) for k, v in thy.assignment(m.thread_id)] for m in h]
attempt("no prepare", c)

def d():
    thy = ClingoDLTheory(); ctl = Control(["1"])
    with ProgramBuilder(ctl) as bld: parse_string("&diff { x } >= 1.", lambda s: thy.rewrite_ast(s, bld.add))
    ctl.ground([("base", [])]); thy.prepare(ctl)
    with ctl.solve(yield_=True, on_model=thy.on_model) as h:
        return [[(str(k), v) for k, v in thy.assignment(m.thread_id)] for m in h]
attempt("no register", d)

def e():
    thy = ClingoDLTheory(); ctl = Control(["1"]); thy.register(ctl)
    with ProgramBuilder(ctl) as bld: parse_string("&diff { x } >= 1. &diff { y } >= 2. &diff { x - y } <= 3. z :- &diff { y - x } > 0.", lambda s: thy.rewrite_ast(s, bld.add))
    ctl.ground([("base", [])]); thy.prepare(ctl)
    with ctl.solve(yield_=True, on_model=thy.on_model) as h:
        return [(sorted(str(a) for a in m.symbols(atoms=True)), thy.get_value(m.thread_id, thy.lookup_symbol(__import__("clingo").Function("x")))) for m in h]
attempt("lookup, atoms", e)
def f():
    thy = ClingoDLTheory(); ctl = Control(["1"]); thy.register(ctl)
    with ProgramBuilder(ctl) as bld: parse_string("&diff { x } >= 1.", lambda s: thy.rewrite_ast(s, bld.add))
    ctl.ground([("base", [])]); thy.prepare(ctl)
    import clingo
    return thy.lookup_symbol(clingo.Function("nothere")), thy.version()
attempt("lookup missing", f)
def g():
    thy = ClingoDLTheory(); ctl = Control(["1"]); thy.register(ctl)
    with ProgramBuilder(ctl) as bld: parse_string("&diff { x - 0 } <= 3. &diff { 0 - x } <= 0. p :- &diff { x - 0 } = 2. :- not p.", lambda s: thy.rewrite_ast(s, bld.add))
    ctl.ground([("base", [])]); thy.prepare(ctl)
    with ctl.solve(yield_=True, on_model=thy.on_model) as h:
        return [[(str(k), v) for k, v in thy.assignment(m.thread_id)] for m in h]
attempt("body =", g)
