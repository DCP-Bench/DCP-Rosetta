from clingo import Control
from clingo.ast import parse_string, ProgramBuilder
from clingodl import ClingoDLTheory
import clingo.theory

print([m for m in dir(clingo.theory.Theory) if not m.startswith("_")])

def run(prg, args=("0",), conf=()):
    thy = ClingoDLTheory()
    try:
        for k, v in conf: thy.configure(k, v)
    except Exception as e:
        print("  CONF ERR", e); return
    ctl = Control(list(args))
    thy.register(ctl)
    try:
        with ProgramBuilder(ctl) as bld:
            parse_string(prg, lambda ast: thy.rewrite_ast(ast, bld.add))
        ctl.ground([("base", [])])
        thy.prepare(ctl)
        with ctl.solve(yield_=True, on_model=thy.on_model) as hnd:
            for m in hnd:
                print("  ", sorted(str(a) for a in m.symbols(shown=True)), sorted((str(k), v) for k, v in thy.assignment(m.thread_id)))
            print("  ", hnd.get())
    except Exception as e:
        print("  ERR", type(e).__name__, e)

print("negation in body")
run("""&diff { x - 0 } <= 3. &diff { 0 - x } <= 0. { b }.
 big :- not &diff { x - 0 } <= 1. #show big/0. #show b/0.""")
print("theory term arithmetic and tuples")
run("d(2). &diff { (a,1) - (a,2) } <= -D*2+1 :- d(D). &diff {(a,2)-0} <= 10. &diff{0-(a,1)} <= 0.", ("1",))
print("strict")
run("&diff { x - 0 } < 3. &diff { 0 - x } <= -2.")
print("!=")
run("&diff { x - 0 } <= 2. &diff { 0 - x } <= -1. &diff { x - 0 } != 1.")
print("rdl")
run("&diff { x - 0 } <= 3/2. &diff { 0 - x } <= -3/2.", conf=[("rdl","yes")])
print("rdl off with decimal")
run("&diff { x - 0 } <= 3/2. &diff { 0 - x } <= 0.")
print("propagate")
run("&diff { x - 0 } <= 1. &diff { 0 - x } <= -1.", conf=[("propagate","full")])
print("bad config")
run("&diff { x } >= 1.", conf=[("propagate","bogus")])
print("sum not allowed")
run("&diff { x + y } <= 3.")
print("var not in any constraint but in rule ")
run("&diff { x - y } <= 3. &diff{ z - 0 } >= 1 :- not &diff { x - y } <= 3.")
print("negative values without lower bound")
run("&diff { x - y } <= -3. &diff { y - 0 } <= 0.", ("1",))
