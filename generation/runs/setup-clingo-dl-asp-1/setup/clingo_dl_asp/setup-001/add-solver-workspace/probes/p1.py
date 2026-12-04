from clingo import Control
from clingo.ast import parse_string, ProgramBuilder
from clingodl import ClingoDLTheory

def run(prg, args=("0",), show_all=True):
    thy = ClingoDLTheory()
    ctl = Control(list(args))
    thy.register(ctl)
    with ProgramBuilder(ctl) as bld:
        parse_string(prg, lambda ast: thy.rewrite_ast(ast, bld.add))
    ctl.ground([("base", [])])
    thy.prepare(ctl)
    out = []
    with ctl.solve(yield_=True, on_model=thy.on_model) as hnd:
        for m in hnd:
            out.append((str(m), sorted((str(k), v) for k, v in thy.assignment(m.thread_id))))
        print(hnd.get())
    for o in out: print(o)
    return out

print("--- basic")
run("&diff { x } >= 1. &diff { y } >= 3. &diff { y - x } <= 2. &diff{ x } <= 3.", ("1",))
print("--- two tasks one machine, disjunctive; show assignment; enumerate answer sets")
run("""
d(a,2). d(b,3).
{ before(a,b) }.
before(b,a) :- not before(a,b).
&diff { a - b } <= -3 :- before(b,a)... 
""".replace("... ", " ") if False else """
d(a,2). d(b,3).
{ ab }.
&diff { s(a) - s(b) } <= -2 :- ab.
&diff { s(b) - s(a) } <= -3 :- not ab.
&diff { 0 - s(a) } <= 0. &diff { 0 - s(b) } <= 0.
&diff { s(a) - 0 } <= 10. &diff { s(b) - 0 } <= 10.
""")
print("--- reified body atom and block")
run("""
&diff { x - 0 } <= 3. &diff { 0 - x } <= 0.
big :- &diff { 0 - x } <= -2.
#show big/0.
""")
print("--- unconstrained var / equality")
run("&diff { x - y } = 4. &diff{ y - 0 } <= 2. &diff { 0 - y } <= 0 .", ("1",))
print("--- unsat")
run("&diff { x - y } <= -1. &diff{ y - x } <= -1.")
