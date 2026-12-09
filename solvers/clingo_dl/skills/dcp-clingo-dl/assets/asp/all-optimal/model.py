"""Every order of three tasks on one machine that achieves the minimal makespan."""
from clingo import Control, Function, Number
from clingo.ast import ProgramBuilder, parse_string
from clingodl import ClingoDLTheory

PROGRAM = """
task(a,0,2). task(b,0,2). task(c,5,2).          % task(name, release time, duration)

&diff { 0 - start(T) } <= -R :- task(T,R,_).
1 { first(X,Y); first(Y,X) } 1 :- task(X,_,_), task(Y,_,_), X < Y.
&diff { start(X) - start(Y) } <= -D :- first(X,Y), task(X,_,D).
&diff { start(T) - makespan } <= -D :- task(T,_,D).

% Bounds on one variable that can be switched off again, so the optimum can be pinned afterwards.
#program bound(kind,v,b).
#external bound(kind,v,b).
&diff { v - 0 } <= b :- bound(upper,v,b).
&diff { 0 - v } <= -b :- bound(lower,v,b).

#show first/2.
"""

thy = ClingoDLTheory()
ctl = Control(["1"])
thy.register(ctl)
with ProgramBuilder(ctl) as builder:
    parse_string(PROGRAM, lambda stm: thy.rewrite_ast(stm, builder.add))
ctl.ground([("base", [])])
objective = Function("makespan")


def bound(kind, value, on=True):
    atom = Function("bound", [Function(kind), objective, Number(value)])
    if on:
        ctl.ground([("bound", atom.arguments)])
    ctl.assign_external(atom, on)


# 1. Prove the optimum: demand strictly better until unsatisfiable.
best, limit = None, None
while True:
    thy.prepare(ctl)
    found = None
    with ctl.solve(yield_=True, on_model=thy.on_model) as handle:
        for model in handle:
            found = thy.get_value(model.thread_id, thy.lookup_symbol(objective))
        handle.get()
    if found is None:
        break
    best = found
    if limit is not None:
        bound("upper", limit, on=False)       # replace the previous bound
    limit = best - 1
    bound("upper", limit)

# 2. Pin the optimum (remove the last bound, fix makespan = best) and list every order.
bound("upper", limit, on=False)
bound("upper", best)
bound("lower", best)
ctl.configuration.solve.models = 0
thy.prepare(ctl)
orders = []
with ctl.solve(yield_=True, on_model=thy.on_model) as handle:
    for model in handle:
        start = {str(s): v for s, v in thy.assignment(model.thread_id)}
        orders.append(" ".join(sorted("abc", key=lambda t: start[f"start({t})"])))
    handle.get()

print("Makespan:", best)
for order in sorted(orders):
    print(order)
print("Optimal orders:", len(orders))
