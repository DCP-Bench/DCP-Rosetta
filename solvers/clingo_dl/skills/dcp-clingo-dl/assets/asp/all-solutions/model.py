"""Enumerate every order of three tasks on one machine when a must come before c."""
from clingo import Control
from clingo.ast import ProgramBuilder, parse_string
from clingodl import ClingoDLTheory

PROGRAM = """
dur(a,2). dur(b,3). dur(c,1).

% One of the two orders for each pair; a cycle (a, b, c, a) is refused by the difference constraints.
1 { first(X,Y); first(Y,X) } 1 :- dur(X,_), dur(Y,_), X < Y.
&diff { start(X) - start(Y) } <= -D :- first(X,Y), dur(X,D).
&diff { 0 - start(T) } <= 0 :- dur(T,_).

% a comes before c.
:- first(c,a).

#show first/2.
"""

thy = ClingoDLTheory()
ctl = Control(["0"])                  # all models
thy.register(ctl)
with ProgramBuilder(ctl) as builder:
    parse_string(PROGRAM, lambda stm: thy.rewrite_ast(stm, builder.add))
ctl.ground([("base", [])])
thy.prepare(ctl)

orders = []
with ctl.solve(yield_=True, on_model=thy.on_model) as handle:
    for model in handle:
        start = {str(symbol): value for symbol, value in thy.assignment(model.thread_id)}
        orders.append(" ".join(sorted("abc", key=lambda t: start[f"start({t})"])))
    result = handle.get()

for order in sorted(orders):
    print(order)
print("Orders:", len(orders))
print("Exhausted:", result.exhausted)
