import time
from clingo import Control, Number, Function
from clingo.ast import parse_string, ProgramBuilder
from clingodl import ClingoDLTheory

PRG = """
d(a,2). d(b,3). d(c,4).
t(T) :- d(T,_).
{ before(X,Y) } :- t(X), t(Y), X < Y.
before(Y,X) :- t(X), t(Y), X < Y, not before(X,Y).
&diff { s(X) - s(Y) } <= -D :- before(X,Y), d(X,D).
&diff { 0 - s(T) } <= 0 :- t(T).
&diff { s(T) - makespan } <= -D :- d(T,D).
"""
BOUNDS = """
#program ub(s,b).
&diff { s - 0 } <= b.
#program lb(s,b).
&diff { 0 - s } <= -b.
"""
thy = ClingoDLTheory()
ctl = Control(["1"])
thy.register(ctl)
with ProgramBuilder(ctl) as bld:
    parse_string(PRG + BOUNDS, lambda ast: thy.rewrite_ast(ast, bld.add))
ctl.ground([("base", [])])
var = Function("makespan")
best = None
while True:
    thy.prepare(ctl)
    found = None
    with ctl.solve(yield_=True, on_model=thy.on_model) as hnd:
        for m in hnd:
            idx = thy.lookup_symbol(var)
            found = (thy.get_value(m.thread_id, idx), {str(k): v for k, v in thy.assignment(m.thread_id)})
        res = hnd.get()
    print(res, found)
    if not found: break
    best = found[0]
    ctl.ground([("ub", [var, Number(best - 1)])])
print("optimum", best)
# blocking nogood for outputs s(a) = v: add integrity constraint with body theory atoms
