"""List every integer assignment of two variables, not only every answer set."""
from clingo import Control
from clingo.ast import ProgramBuilder, parse_string
from clingodl import ClingoDLTheory

PROGRAM = """
&diff { 0 - x } <= 0. &diff { x - 0 } <= 2.
&diff { 0 - y } <= 0. &diff { y - 0 } <= 2.
&diff { x - y } <= 0.                       % x <= y
"""

thy = ClingoDLTheory()
ctl = Control(["1"])
thy.register(ctl)


def add(text):
    with ProgramBuilder(ctl) as builder:
        parse_string(text, lambda stm: thy.rewrite_ast(stm, builder.add))


add(PROGRAM)
ctl.ground([("base", [])])

solutions = []
while True:
    thy.prepare(ctl)
    found = None
    with ctl.solve(yield_=True, on_model=thy.on_model) as handle:
        for model in handle:
            found = {str(s): v for s, v in thy.assignment(model.thread_id)}
        handle.get()
    if found is None:
        break
    solutions.append((found["x"], found["y"]))
    # Rule out exactly this pair of values: the next model must differ in x or in y.
    part = f"block{len(solutions)}"
    add(f"#program {part}.\n:- &diff {{ x - 0 }} = {found['x']}, &diff {{ y - 0 }} = {found['y']}.")
    ctl.ground([(part, [])])

for x, y in sorted(solutions):
    print(f"x={x} y={y}")
print("Solutions:", len(solutions))
