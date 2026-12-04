import json, sys
from clingo import Control

n = json.load(open(sys.argv[1]))["n"]
PROGRAM = f"""
row(0..{n-1}). col(0..{n-1}).
1 {{ q(R,C) : col(C) }} 1 :- row(R).
:- q(R1,C), q(R2,C), R1 < R2.
:- q(R1,C1), q(R2,C2), R1 < R2, R2 - R1 == |C2 - C1|.
#show q/2.
"""
ctl = Control(["0"])
ctl.add("base", [], PROGRAM)
ctl.ground([("base", [])])
with ctl.solve(yield_=True) as handle:
    sols = []
    for model in handle:
        cols = {}
        for a in model.symbols(shown=True):
            cols[a.arguments[0].number] = a.arguments[1].number
        sols.append([cols[i] for i in range(n)])
    res = handle.get()
if sols:
    for s in sols:
        print(json.dumps({"queens": s}))
else:
    print(json.dumps({"status": "unsatisfiable"}))
