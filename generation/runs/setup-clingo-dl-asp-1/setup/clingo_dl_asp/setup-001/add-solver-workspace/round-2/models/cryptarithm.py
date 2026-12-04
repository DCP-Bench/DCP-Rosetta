import json, sys
from clingo import Control

inst = json.load(open(sys.argv[1]))
words = inst["addends"] + [inst["sum"]]
coef = {}
for i, w in enumerate(words):
    sign = -1 if i == len(words) - 1 else 1
    for p, ch in enumerate(reversed(w)):
        coef[ch] = coef.get(ch, 0) + sign * 10 ** p
facts = "".join(f'letter("{c}"). coef("{c}",{v}). ' for c, v in coef.items())
facts += "".join(f'lead("{w[0]}"). ' for w in words if len(w) > 1)
PROGRAM = facts + """
1 { digit(L,D) : D = 0..9 } 1 :- letter(L).
:- D = 0..9, 2 { digit(L,D) : letter(L) }.
:- lead(L), digit(L,0).
:- #sum { W*D,L : coef(L,W), digit(L,D) } != 0.
#show digit/2.
"""
ctl = Control(["1"])
ctl.add("base", [], PROGRAM)
ctl.ground([("base", [])])
sol = None
with ctl.solve(yield_=True) as handle:
    for model in handle:
        sol = {a.arguments[0].string: a.arguments[1].number for a in model.symbols(shown=True)}
    handle.get()
print(json.dumps({"digits": sol} if sol is not None else {"status": "unsatisfiable"}))
