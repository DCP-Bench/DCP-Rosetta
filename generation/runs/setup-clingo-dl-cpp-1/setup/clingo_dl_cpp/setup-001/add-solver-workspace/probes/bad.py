from clingo import Control
from clingo.ast import ProgramBuilder, parse_string
from clingodl import ClingoDLTheory
thy = ClingoDLTheory(); ctl = Control(["1"]); thy.register(ctl)
def step(name, f):
    try: f(); print(name, "ok")
    except Exception as e: print(name, "raised", type(e).__name__, e)
def add():
    with ProgramBuilder(ctl) as b: parse_string("&diff { x + y } <= 3.", lambda s: thy.rewrite_ast(s, b.add))
step("add", add)
step("ground", lambda: ctl.ground([("base", [])]))
step("prepare", lambda: thy.prepare(ctl))
def solve():
    with ctl.solve(yield_=True, on_model=thy.on_model) as h:
        for m in h: pass
        h.get()
step("solve", solve)
