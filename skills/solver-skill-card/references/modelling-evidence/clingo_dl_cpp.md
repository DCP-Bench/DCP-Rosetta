# Efficient modelling evidence: clingo_dl_cpp

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Sources: `/opt/clingo/include/clingo-dl.h` and `clingo.hh` (clingo-dl 1.5.1, clingo 5.8.3) in `dcp-eval/clingo_dl_cpp:v1`, the `/opt/clingo/bin/clingo-dl --help=3` option list and its `--stats` block `DifferenceLogic` (`Edges`, `Variables`), the shipped `dcp-clingo-dl` skill (interfaces/cpp.md, assets/cpp) and the C++ integration's CONTRACT.md for how models are built. No generated models exist for this solver; the levers are the Python card's (same engine), re-run here through the C API. The C++ and Python integrations run the same libclingo-dl and the same ASP text, so the ground-size and edge claims were measured with the application of this image too.
Scratch files (not in the repo): k.cpp, apiall.cpp, noacq.cpp, noh.cpp, amb.cpp, addctl.cpp, err.cpp, k0.cpp, k1.cpp, combined.cpp, lb.cpp, runfinal.cpp, edges.sh, prog_final.lp.
Build and run: `docker run --rm --network=none -v $PWD:/w --entrypoint sh dcp-eval/clingo_dl_cpp:v1 /w/build.sh <name>` with build.sh = `g++ -std=c++17 -O1 -Wall -I/opt/clingo/include -L/opt/clingo/lib /w/$1.cpp -o /tmp/$1 -lclingo-dl -lclingo -Wl,-rpath,/opt/clingo/lib && /tmp/$1` (no warnings).

## Verification runs
- Card example (extracted from the card, k.cpp): `22 { take(1), take(2) }`
- apiall.cpp (every API form: `clingodl_create`, `clingodl_configure("propagate", "full")`, `clingodl_register`, `clingodl_rewrite_ast` through `forward`, `clingodl_prepare`, a `SolveEventHandler` calling `clingodl_on_model`, `clingodl_lookup_symbol`, `clingodl_assignment_has_value`, `clingodl_assignment_get_value`, `clingodl_assignment_begin` / `next`, `clingodl_get_symbol`, `model.cost()`, `handle.get().is_exhausted()`, the `upper` part loop, choice rules, `#sum`, `#count`, `#max`, reified `late(J)`, `#minimize`): 
  `s(1)=8 s(2)=0 makespan=10 m=11 cost 1 { late(1) }` / `s(1)=4 s(2)=0 makespan=6 m=7 cost 1 { late(1) }` / `s(1)=0 s(2)=0 makespan=2 m=3 cost 0 { }` / `unsat 1 exhausted 1` / `best 2`.
- Semantics tested: without `clingo_ast_acquire(ast)` in `forward` (noacq.cpp) -> `Segmentation fault`; `ctl.solve({}, nullptr, false, true)` (amb.cpp) -> `call of overloaded 'solve(...)' is ambiguous`; `ctl.add` of `&diff` text (addctl.cpp) -> `no definition found for theory atom: diff/0` then `grounding stopped because of errors`; `&diff { x + y } <= 3.` (err.cpp) -> `std::runtime_error` "normalizing difference constraint failed: only constraints of form &diff {u - v} <= b are accepted" when the first solve starts; `Control ctl{{"0"}}` with `#maximize` -> `exh 1 22 { take(1), take(2) }` (k0.cpp), `Control ctl{{"1"}}` -> `exh 0 0 { }` (k1.cpp); reading the assignment without a handler also worked in a single-thread run (noh.cpp: `x=3`), so the card gives the handler as the documented way (header: "callback on every model") and does not claim it is required.
- Combined model of the bullets (combined.cpp: bounds, `<=` rows, one `before` atom per pair with `not before`, `upper` loop, `#sum` budget, reified atom, plus a maximise loop with `best + 1`): `8 7` (brute force 8 and 7).
- Card idioms with the card's names (runfinal.cpp on prog_final.lp, 5 tasks, 2 resources, precedence): `17` (brute force over all 2^6 pair orders: 17).

## Claims check
- "an unbounded variable goes negative, so a minimisation reports a wrong optimum or never ends": CONFIRMED (lb.cpp, ft06, loop capped at 3000 iterations): complete model `base 55`; no lower bound on starts but `makespan >= 0` -> `A 0` (wrong); no lower bound on either -> `C -2829` still improving at the cap.
- "one atom per pair grounds half the atoms": CONFIRMED with `/opt/clingo/bin/clingo-dl --stats 1` on ft10: 2041 atoms and 450 solver variables against 4291 and 1350; edges 1191 in both.
- "`<=`, `>=`, `<`, `>` add one graph edge, `=` and `!=` two": CONFIRMED by the `Edges` statistic (edges.sh: 1, 1, 1, 2, 2 for `<=`, `>=`, `<`, `=`, `!=`; the `>` row 1 was counted in the Python image); precedence rows as `=`: 1281 edges against 1191.
- "a `&diff` atom in a body two": CONFIRMED (2 edges against 1 in a head, for `<=`, `not <=` and `>=`).
- "objective variable plus the `upper` loop": CONFIRMED (combined.cpp, runfinal.cpp, the maximise loop with `best + 1`).
- "`#minimize` over reified atoms": CONFIRMED in apiall.cpp (costs 1, 1, 0 for the improving models) and, against brute force, in the Python image (late.py of the clingo_dl_asp evidence, same library).
- "`&diff` has no sums": CONFIRMED (err.cpp).
- DROPPED: any speed claim for `propagate = full` or `add-mutexes` (measured slower for `full` on ft10 in the Python image, 63 s against 17.5 s) and for a tight explicit horizon (no difference).
Totals: confirmed 8, rewritten 1, dropped 2 (the first draft of the bound bullet said only "never ends"; the wrong-optimum case was added).
