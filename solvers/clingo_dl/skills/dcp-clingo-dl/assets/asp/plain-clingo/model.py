"""Colour a graph with as few colours as possible: plain clingo, no &diff and no theory."""
from clingo import Control

PROGRAM = """
node(X) :- edge(X,_).  node(Y) :- edge(_,Y).
color(1..k).
1 { colored(X,C) : color(C) } 1 :- node(X).
:- edge(X,Y), colored(X,C), colored(Y,C).
used(C) :- colored(_,C).
#minimize { 1,C : used(C) }.
#show colored/2.
"""

edges = [(1, 2), (2, 3), (3, 1), (3, 4), (4, 5)]      # a triangle with a tail
facts = "".join(f"edge({x},{y}). " for x, y in edges)

ctl = Control(["1", "-c", "k=4"])                      # one model at a time; the constant k from the command line
ctl.configuration.solve.opt_mode = "optN"              # improving models; the last one is proven optimal
ctl.add("base", [], facts + PROGRAM)                   # no &diff: ctl.add is fine and no theory is needed
ctl.ground([("base", [])])

last = cost = proven = None
with ctl.solve(yield_=True) as handle:
    for model in handle:
        last = sorted(str(atom) for atom in model.symbols(shown=True))
        cost, proven = model.cost[0], model.optimality_proven
    handle.get()

print("Colours:", cost, "(proven)" if proven else "(not proven)")
print(" ".join(last))
