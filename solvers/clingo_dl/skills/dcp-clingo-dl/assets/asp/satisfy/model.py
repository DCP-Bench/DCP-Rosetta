"""One machine, four tasks with release times and a common deadline: find a schedule."""
from clingo import Control
from clingo.ast import ProgramBuilder, parse_string
from clingodl import ClingoDLTheory

TASKS = {"a": (0, 3), "b": (2, 2), "c": (0, 4), "d": (5, 2)}   # name: (release time, duration)
DEADLINE = 14

PROGRAM = """
% Every task starts at or after its release time and ends by the deadline.
&diff { 0 - start(T) } <= -R :- task(T,R,_).
&diff { start(T) - 0 } <= H - D :- task(T,_,D), deadline(H).

% The machine runs one task at a time: for every pair, one finishes before the other starts.
1 { first(X,Y); first(Y,X) } 1 :- task(X,_,_), task(Y,_,_), X < Y.
&diff { start(X) - start(Y) } <= -D :- first(X,Y), task(X,_,D).
"""

facts = "".join(f"task({t},{r},{d}). " for t, (r, d) in TASKS.items()) + f"deadline({DEADLINE})."

thy = ClingoDLTheory()
ctl = Control(["1"])
thy.register(ctl)
with ProgramBuilder(ctl) as builder:
    parse_string(PROGRAM + facts, lambda stm: thy.rewrite_ast(stm, builder.add))
ctl.ground([("base", [])])
thy.prepare(ctl)

with ctl.solve(yield_=True, on_model=thy.on_model) as handle:
    start = None
    for model in handle:
        start = {str(symbol): value for symbol, value in thy.assignment(model.thread_id)}
    result = handle.get()

print("Satisfiable:", result.satisfiable)
for name, (release, duration) in sorted(TASKS.items(), key=lambda item: start[f"start({item[0]})"]):
    begin = start[f"start({name})"]
    print(f"{name}: {begin} to {begin + duration}")
ends = sorted((start[f"start({n})"], start[f"start({n})"] + d) for n, (_, d) in TASKS.items())
valid = (all(start[f"start({n})"] >= r and start[f"start({n})"] + d <= DEADLINE for n, (r, d) in TASKS.items())
         and all(a_end <= b_begin for (_, a_end), (b_begin, _) in zip(ends, ends[1:])))
print("Valid:", valid)
