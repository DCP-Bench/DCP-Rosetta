import json, sys
from clingo import Control

inst = json.load(open(sys.argv[1]))
n = inst["n_nodes"]
if n == 0:
    print(json.dumps({"colour": []})); sys.exit()
facts = f"node(0..{n-1}). col(0..{n-1}). " + "".join(f"edge({a},{b}). " for a, b in inst["edges"])
PROGRAM = facts + """
1 { colour(N,C) : col(C) } 1 :- node(N).
:- edge(A,B), colour(A,C), colour(B,C).
used(C) :- colour(_,C).
#minimize { 1,C : used(C) }.
#show colour/2.
"""
ctl = Control(["1"])
ctl.configuration.solve.opt_mode = "optN"
ctl.add("base", [], PROGRAM)
ctl.ground([("base", [])])
last = None
with ctl.solve(yield_=True) as handle:
    for model in handle:
        last = model
        sol = [0] * n
        for a in model.symbols(shown=True):
            sol[a.arguments[0].number] = a.arguments[1].number
        best = sol
    handle.get()
print(json.dumps({"colour": best}))
