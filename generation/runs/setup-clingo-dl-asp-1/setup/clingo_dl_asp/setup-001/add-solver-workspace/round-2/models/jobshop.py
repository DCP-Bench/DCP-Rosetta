import json, sys
import clingo
from clingo import Control, Function, Number
from clingo.ast import ProgramBuilder, parse_string
from clingodl import ClingoDLTheory

jobs = json.load(open(sys.argv[1]))["jobs"]
horizon = sum(d for job in jobs for _, d in job)
facts = f"horizon({horizon}). "
for j, job in enumerate(jobs):
    for k, (m, d) in enumerate(job):
        facts += f"task({j},{k},{m},{d}). "
PROGRAM = facts + """
&diff { 0 - start(J,K) } <= 0 :- task(J,K,_,_).
&diff { start(J,K) - makespan } <= -D :- task(J,K,_,D).
&diff { 0 - makespan } <= 0.
&diff { makespan - 0 } <= H :- horizon(H).
&diff { start(J,K) - start(J,K+1) } <= -D :- task(J,K,_,D), task(J,K+1,_,_).
1 { first(J1,K1,J2,K2); first(J2,K2,J1,K1) } 1 :-
    task(J1,K1,M,_), task(J2,K2,M,_), (J1,K1) < (J2,K2).
&diff { start(J1,K1) - start(J2,K2) } <= -D :- first(J1,K1,J2,K2), task(J1,K1,_,D).
#show first/4.
#program upper(v,b).
&diff { v - 0 } <= b.
"""
thy = ClingoDLTheory()
ctl = Control(["1"])
thy.register(ctl)
with ProgramBuilder(ctl) as builder:
    parse_string(PROGRAM, lambda stm: thy.rewrite_ast(stm, builder.add))
ctl.ground([("base", [])])
objective = Function("makespan")
best, sched = None, None
while True:
    thy.prepare(ctl)
    found = None
    with ctl.solve(yield_=True, on_model=thy.on_model) as handle:
        for model in handle:
            vals = {str(s): v for s, v in thy.assignment(model.thread_id)}
            found = (vals["makespan"], vals)
        handle.get()
    if found is None:
        break
    best, sched = found
    ctl.ground([("upper", [objective, Number(best - 1)])])
if sched is None:
    print(json.dumps({"status": "unsatisfiable"}))
else:
    print(json.dumps({"start": [[sched[f"start({j},{k})"] for k in range(len(job))]
                                for j, job in enumerate(jobs)]}))
