"""A chain of three tasks must finish by a deadline: maximise how late the first one can begin."""
from clingo import Control, Function, Number
from clingo.ast import ProgramBuilder, parse_string
from clingodl import ClingoDLTheory

PROGRAM = """
dur(1,3). dur(2,4). dur(3,2). deadline(20).      % tasks 1, 2, 3 run in this order

% A task starts after its predecessor ends, and the last one ends by the deadline.
&diff { start(T) - start(T+1) } <= -D :- dur(T,D), dur(T+1,_).
&diff { start(T) - 0 } <= H - D :- dur(T,D), not dur(T+1,_), deadline(H).

% latest is a lower bound of the first start; maximising it measures the slack.
&diff { latest - start(1) } <= 0.
&diff { 0 - latest } <= 0.

#program lower(v,b).
&diff { 0 - v } <= -b.
"""

thy = ClingoDLTheory()
ctl = Control(["1"])
thy.register(ctl)
with ProgramBuilder(ctl) as builder:
    parse_string(PROGRAM, lambda stm: thy.rewrite_ast(stm, builder.add))
ctl.ground([("base", [])])

objective = Function("latest")
best = None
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
    ctl.ground([("lower", [objective, Number(best + 1)])])      # demand strictly more

print("Latest start:", best)
