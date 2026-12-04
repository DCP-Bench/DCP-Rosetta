"""Two tasks that cannot both fit before the deadline: the problem has no solution."""
from clingo import Control
from clingo.ast import ProgramBuilder, parse_string
from clingodl import ClingoDLTheory

PROGRAM = """
task(a,4). task(b,3). deadline(6).               % task(name, duration)

&diff { 0 - start(T) } <= 0 :- task(T,_).
&diff { start(T) - 0 } <= H - D :- task(T,D), deadline(H).
1 { first(X,Y); first(Y,X) } 1 :- task(X,_), task(Y,_), X < Y.
&diff { start(X) - start(Y) } <= -D :- first(X,Y), task(X,D).
"""

thy = ClingoDLTheory()
ctl = Control(["1"])
thy.register(ctl)
with ProgramBuilder(ctl) as builder:
    parse_string(PROGRAM, lambda stm: thy.rewrite_ast(stm, builder.add))
ctl.ground([("base", [])])
thy.prepare(ctl)

with ctl.solve(yield_=True, on_model=thy.on_model) as handle:
    models = sum(1 for _ in handle)
    result = handle.get()

print("Models:", models)
print("Unsatisfiable:", result.unsatisfiable)
