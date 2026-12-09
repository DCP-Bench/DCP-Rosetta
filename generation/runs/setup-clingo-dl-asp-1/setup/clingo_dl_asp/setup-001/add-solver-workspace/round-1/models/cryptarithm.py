import json, sys
from collections import defaultdict
from clingo import Control

inst = json.load(open(sys.argv[1]))
addends, total = inst["addends"], inst["sum"]
letters = sorted(set("".join(addends) + total))
coef = defaultdict(int)
for w in addends:
    for k, ch in enumerate(reversed(w)):
        coef[ch] += 10 ** k
for k, ch in enumerate(reversed(total)):
    coef[ch] -= 10 ** k
facts = "".join(f'letter("{l}"). coef("{l}",{coef[l]}). ' for l in letters)
facts += "".join(f'lead("{w[0]}"). ' for w in addends + [total] if len(w) > 1)
PROGRAM = facts + """
digit(0..9).
1 { val(L,D) : digit(D) } 1 :- letter(L).
:- val(L1,D), val(L2,D), L1 < L2.
:- lead(L), val(L,0).
:- not #sum { W*D,L : coef(L,W), val(L,D) } = 0.
#show val/2.
"""
ctl = Control(["1"])
ctl.add("base", [], PROGRAM)
ctl.ground([("base", [])])
digits = None
with ctl.solve(yield_=True) as handle:
    for model in handle:
        digits = {a.arguments[0].string: a.arguments[1].number for a in model.symbols(shown=True)}
    handle.get()
print(json.dumps({"digits": digits} if digits else {"status": "unsatisfiable"}))
