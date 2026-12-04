"""One machine: minimise the number of late jobs. A reified difference constraint says when a job is late."""
from itertools import permutations
from clingo import Control
from clingo.ast import ProgramBuilder, parse_string
from clingodl import ClingoDLTheory

JOBS = {"a": (4, 5), "b": (3, 6), "c": (2, 7), "d": (5, 9), "e": (3, 10)}   # name: (duration, due date)

PROGRAM = """
&diff { 0 - start(J) } <= 0 :- job(J,_,_).
1 { first(X,Y); first(Y,X) } 1 :- job(X,_,_), job(Y,_,_), X < Y.
&diff { start(X) - start(Y) } <= -D :- first(X,Y), job(X,D,_).

% late(J) holds exactly when the job ends after its due date: start(J) + D > Due.
% A theory atom in a rule body is true when its constraint holds, and its negation is enforced otherwise.
late(J) :- &diff { start(J) - 0 } > Due - D, job(J,D,Due).

#minimize { 1,J : late(J) }.
#show late/1.
"""

facts = "".join(f"job({j},{d},{due}). " for j, (d, due) in JOBS.items())

thy = ClingoDLTheory()
ctl = Control(["1"])
ctl.configuration.solve.opt_mode = "optN"          # improving models; the last one is proven optimal
thy.register(ctl)
with ProgramBuilder(ctl) as builder:
    parse_string(facts + PROGRAM, lambda stm: thy.rewrite_ast(stm, builder.add))
ctl.ground([("base", [])])
thy.prepare(ctl)

with ctl.solve(yield_=True, on_model=thy.on_model) as handle:
    best = None
    for model in handle:
        best = (model.cost[0], sorted(str(a.arguments[0]) for a in model.symbols(shown=True)), model.optimality_proven)
    handle.get()

print("Late jobs:", best[0], best[1], "(proven)" if best[2] else "(not proven)")

# Brute force over all orders, jobs running back to back.
def late(order):
    time, count = 0, 0
    for j in order:
        time += JOBS[j][0]
        count += time > JOBS[j][1]
    return count

print("Matches brute force:", best[0] == min(late(p) for p in permutations(JOBS)))
