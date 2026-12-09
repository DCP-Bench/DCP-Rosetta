# Graph colouring (plain clingo, no theory)

**Problem:** colour the nodes of a graph so that neighbours differ, with as few colours as possible.
**Shows:** a program with no `&diff` needs no theory: a plain `Control`, `ctl.add`, `ground`, `solve` with no theory; facts built from Python data; a constant passed with `-c`; `#minimize` with `opt_mode = optN` and one model, the last of which is proven optimal; reading the shown atoms (`model.symbols(shown=True)`).
**Run:** `python3 model.py`
**Expected:** `Colours: 3 (proven)`
