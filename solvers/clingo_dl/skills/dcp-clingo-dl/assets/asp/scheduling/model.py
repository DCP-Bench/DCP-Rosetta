"""Job shop: every job is a sequence of operations on machines; minimise the makespan.

Usage: python3 model.py [data.json]   (default data.json beside this file)
The file holds {"jobs": [[[machine, duration], ...], ...]}.
"""
import json
import sys
from pathlib import Path
from clingo import Control, Function, Number
from clingo.ast import ProgramBuilder, parse_string
from clingodl import ClingoDLTheory

path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("data.json")
jobs = json.loads(path.read_text())["jobs"]

PROGRAM = """
% op(Job, Position, Machine, Duration); every operation starts at time 0 or later.
&diff { 0 - start(J,K) } <= 0 :- op(J,K,_,_).

% Operations of one job run in order.
&diff { start(J,K) - start(J,K+1) } <= -D :- op(J,K,_,D), op(J,K+1,_,_).

% Two operations on the same machine do not overlap: choose which one is first.
1 { first(J,K,L,M); first(L,M,J,K) } 1 :- op(J,K,P,_), op(L,M,P,_), (J,K) < (L,M).
&diff { start(J,K) - start(L,M) } <= -D :- first(J,K,L,M), op(J,K,_,D).

% The makespan is at least the end of the last operation of every job.
&diff { start(J,K) - makespan } <= -D :- op(J,K,_,D), not op(J,K+1,_,_).
&diff { 0 - makespan } <= 0.

#program upper(v,b).
&diff { v - 0 } <= b.
"""

facts = "".join(f"op({j},{k},{m},{d}). " for j, job in enumerate(jobs) for k, (m, d) in enumerate(job))

thy = ClingoDLTheory()
ctl = Control(["1"])
thy.register(ctl)
with ProgramBuilder(ctl) as builder:
    parse_string(facts + PROGRAM, lambda stm: thy.rewrite_ast(stm, builder.add))
ctl.ground([("base", [])])

objective = Function("makespan")
best = start = None
while True:
    thy.prepare(ctl)
    found = None
    with ctl.solve(yield_=True, on_model=thy.on_model) as handle:
        for model in handle:
            values = {str(s): v for s, v in thy.assignment(model.thread_id)}
            found = values["makespan"], values
        handle.get()
    if found is None:
        break
    best, start = found
    ctl.ground([("upper", [objective, Number(best - 1)])])

print("Makespan:", best)
for j, job in enumerate(jobs):
    print(f"job {j}:", " ".join(f"m{m}@{start[f'start({j},{k})']}" for k, (m, d) in enumerate(job)))
# Check the schedule independently.
ok = all(start[f"start({j},{k})"] + d <= start[f"start({j},{k + 1})"] for j, job in enumerate(jobs)
         for k, (m, d) in enumerate(job[:-1]))
spans = {}
for j, job in enumerate(jobs):
    for k, (m, d) in enumerate(job):
        spans.setdefault(m, []).append((start[f"start({j},{k})"], start[f"start({j},{k})"] + d))
ok = ok and all(a_end <= b_begin for s in spans.values() for (_, a_end), (b_begin, _) in zip(sorted(s), sorted(s)[1:]))
print("Valid:", ok)
