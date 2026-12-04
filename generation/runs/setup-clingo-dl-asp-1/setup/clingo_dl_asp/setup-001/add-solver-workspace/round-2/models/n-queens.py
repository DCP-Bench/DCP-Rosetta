import json, sys
from clingo import Control

n = json.load(open(sys.argv[1]))["n"]
PROGRAM = f"""
row(0..{n-1}). col(0..{n-1}).
1 {{ queen(R,C) : col(C) }} 1 :- row(R).
:- col(C), 2 {{ queen(R,C) : row(R) }}.
:- queen(R1,C1), queen(R2,C2), R1 < R2, R2 - R1 == |C1 - C2|.
#show queen/2.
"""
ctl = Control(["1"])
ctl.add("base", [], PROGRAM)
ctl.ground([("base", [])])
sol = None
with ctl.solve(yield_=True) as handle:
    for model in handle:
        sol = [0] * n
        for a in model.symbols(shown=True):
            sol[a.arguments[0].number] = a.arguments[1].number
    handle.get()
print(json.dumps({"queens": sol} if sol is not None else {"status": "unsatisfiable"}))
