import json, sys
from clingo import Control

inst = json.load(open(sys.argv[1]))
n = inst["n_nodes"]
facts = f"node(0..{max(n-1,0)}). " if n > 0 else ""
facts += "".join(f"edge({u},{v}). " for u, v in inst["edges"])
PROGRAM = facts + f"""
colour(0..{max(n-1,0)}).
1 {{ col(N,C) : colour(C) }} 1 :- node(N).
:- edge(U,V), col(U,C), col(V,C).
used(C) :- col(_,C).
#minimize {{ 1,C : used(C) }}.
#show col/2.
"""
ctl = Control(["1"])
ctl.configuration.solve.opt_mode = "optN"
ctl.add("base", [], PROGRAM)
ctl.ground([("base", [])])
best = None
with ctl.solve(yield_=True) as handle:
    for model in handle:
        c = {a.arguments[0].number: a.arguments[1].number for a in model.symbols(shown=True)}
        best = ([c[i] for i in range(n)], model.optimality_proven)
    handle.get()
print(json.dumps({"colour": best[0]}))
print("proven:", best[1], file=sys.stderr)
