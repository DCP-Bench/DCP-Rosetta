import json, sys
from clingo import Control, Function, Number
from clingo.ast import ProgramBuilder, parse_string
from clingodl import ClingoDLTheory

jobs = json.load(open(sys.argv[1]))["jobs"]
facts = "".join(f"op({j},{k},{m},{d}). " for j, job in enumerate(jobs) for k, (m, d) in enumerate(job))
PROGRAM = facts + """
&diff { 0 - start(J,K) } <= 0 :- op(J,K,_,_).
&diff { start(J,K) - start(J,K+1) } <= -D :- op(J,K,_,D), op(J,K+1,_,_).
1 { first(J,K,L,M); first(L,M,J,K) } 1 :- op(J,K,P,_), op(L,M,P,_), (J,K) < (L,M).
&diff { start(J,K) - start(L,M) } <= -D :- first(J,K,L,M), op(J,K,_,D).
&diff { start(J,K) - makespan } <= -D :- op(J,K,_,D), not op(J,K+1,_,_).
&diff { 0 - makespan } <= 0.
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
best = sol = None
while True:
    thy.prepare(ctl)
    found = None
    with ctl.solve(yield_=True, on_model=thy.on_model) as handle:
        for model in handle:
            vals = {str(s): v for s, v in thy.assignment(model.thread_id)}
            found = vals
        handle.get()
    if found is None:
        break
    sol, best = found, found["makespan"]
    ctl.ground([("upper", [objective, Number(best - 1)])])
if sol is None:
    print(json.dumps({"status": "unsatisfiable"}))
else:
    print(json.dumps({"start": [[sol[f"start({j},{k})"] for k in range(len(job))] for j, job in enumerate(jobs)]}))
    print("makespan", best, file=sys.stderr)
