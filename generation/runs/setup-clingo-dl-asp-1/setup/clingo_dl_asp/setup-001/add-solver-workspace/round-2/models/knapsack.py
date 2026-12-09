import json, sys
from clingo import Control

inst = json.load(open(sys.argv[1]))
n = len(inst["weights"])
facts = "".join(f"w({i},{w}). v({i},{v}). " for i, (w, v) in enumerate(zip(inst["weights"], inst["values"])))
facts += f"cap({inst['capacity']}). item(0..{n-1})." if n else f"cap({inst['capacity']})."
PROGRAM = facts + """
{ take(I) : item(I) }.
:- cap(C), #sum { W,I : take(I), w(I,W) } > C.
#maximize { V,I : take(I), v(I,V) }.
#show take/1.
"""
ctl = Control(["1"])
ctl.configuration.solve.opt_mode = "optN"
ctl.add("base", [], PROGRAM)
ctl.ground([("base", [])])
best = None
with ctl.solve(yield_=True) as handle:
    for model in handle:
        t = [0] * n
        for a in model.symbols(shown=True):
            t[a.arguments[0].number] = 1
        best = t
    handle.get()
print(json.dumps({"take": best}))
