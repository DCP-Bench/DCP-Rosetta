import json, sys
from clingo import Control

inst = json.load(open(sys.argv[1]))
w, v, cap = inst["weights"], inst["values"], inst["capacity"]
n = len(w)
facts = "".join(f"item({i},{w[i]},{v[i]}). " for i in range(n)) + f"cap({cap}). "
PROGRAM = facts + """
{ take(I) } :- item(I,_,_).
:- cap(C), #sum { W,I : take(I), item(I,W,_) } > C.
#maximize { V,I : take(I), item(I,_,V) }.
#show take/1.
"""
ctl = Control(["0"])
ctl.configuration.solve.opt_mode = "optN"
ctl.add("base", [], PROGRAM)
ctl.ground([("base", [])])
sols = []
with ctl.solve(yield_=True) as handle:
    for model in handle:
        if model.optimality_proven:
            t = {a.arguments[0].number for a in model.symbols(shown=True)}
            sols.append([1 if i in t else 0 for i in range(n)])
    handle.get()
for s in sols:
    print(json.dumps({"take": s}))
