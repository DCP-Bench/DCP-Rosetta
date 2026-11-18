"""One machine, three tasks with release times: minimise the makespan, a difference-logic variable."""
from clingo import Control, Function, Number
from clingo.ast import ProgramBuilder, parse_string
from clingodl import ClingoDLTheory

PROGRAM = """
task(a,0,3). task(b,6,2). task(c,1,4).          % task(name, release time, duration)

&diff { 0 - start(T) } <= -R :- task(T,R,_).
1 { first(X,Y); first(Y,X) } 1 :- task(X,_,_), task(Y,_,_), X < Y.
&diff { start(X) - start(Y) } <= -D :- first(X,Y), task(X,_,D).

% makespan is at least the end of every task; minimising it gives the earliest finish.
&diff { start(T) - makespan } <= -D :- task(T,_,D).

% A bound that is grounded later, once per improvement: makespan <= V.
#program upper(v,b).
&diff { v - 0 } <= b.
"""

thy = ClingoDLTheory()
ctl = Control(["1"])
thy.register(ctl)
with ProgramBuilder(ctl) as builder:
    parse_string(PROGRAM, lambda stm: thy.rewrite_ast(stm, builder.add))
ctl.ground([("base", [])])

# clingo-dl's Python module has no optimiser: ask for any model, then demand a strictly better value.
objective = Function("makespan")
best, schedule = None, None
while True:
    thy.prepare(ctl)
    found = None
    with ctl.solve(yield_=True, on_model=thy.on_model) as handle:
        for model in handle:
            index = thy.lookup_symbol(objective)
            found = (thy.get_value(model.thread_id, index),
                     {str(s): v for s, v in thy.assignment(model.thread_id)})
        handle.get()
    if found is None:               # nothing better exists: the last value is the optimum
        break
    best, schedule = found
    ctl.ground([("upper", [objective, Number(best - 1)])])

print("Makespan:", best)
print(", ".join(f"{k}={v}" for k, v in sorted(schedule.items()) if k.startswith("start")))
