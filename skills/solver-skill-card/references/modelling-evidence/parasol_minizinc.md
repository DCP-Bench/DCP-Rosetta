# Efficient modelling evidence: parasol_minizinc

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Sources (image dcp-eval/parasol_minizinc:v1, Parasol 1.6.1, MiniZinc 2.9.7; `docker run --rm --network=none -v $PWD:/w --user 65534 -e HOME=/tmp --entrypoint sh dcp-eval/parasol_minizinc:v1 -c '...'`, scratch files in /tmp/claude-1000/parasol, no generated_models exist for this solver, so the levers come from the portfolio's compiled FlatZinc and from the failures seen below):
- Portfolio and run line: /usr/local/share/minizinc/solvers/parasol.msc (`parasol sso ... --ai svc-ek1 --static-schedule static-schedules/ek1.csv --backup-solver`), /app/static-schedules/ek1.csv (cp-sat, dexter, pumpkin, choco, gurobi, picat, yuck, one core each), `parasol sso --help`. Run from /tmp: stderr `Portfolio solver failed, falling back to backup solver`, CP-SAT alone answers.
- Per-member libraries: msc `mznlib` of choco, cp-sat, pumpkin, picat, yuck (dexter's is a C++ header directory, gurobi uses /usr/local/share/minizinc/linear). `--verbosity info` log: one `starting compilation for solver` per member.
- Globals matrix: scratch m/*.mzn (20 single-global models) compiled with `minizinc -c --solver <member>`, FlatZinc grepped for `fzn_*`, `ortools_*`, `choco_fzn*`, `picat_*`, `pumpkin_*`, `yuck_*` constraint names (matrix.sh). all_different, table, cumulative: global in cp-sat, choco, pumpkin, picat, yuck, none in dexter and gurobi; Pumpkin's library holds only all_different_int, cumulative, disjunctive_strict, table_int (disjunctive is global in cp-sat, choco, pumpkin, yuck, not picat); lex_lesseq global in cp-sat, choco, picat, yuck.
- Linear: lin.mzn compiled for all seven members: `int_lin_eq` and `int_lin_le`, no other constraint, in each.
- Bounds: vb.mzn (`var int: t; var int: y; t * y = 12 /\ u != t`) gives `var int` in six FlatZinc files and for gurobi `Error: assertion failed: Variable ... needs finite upper bound for a big-M constraint` (linear/redefs_lin_reifs.mzn); vb3 (`b <-> t > u`) and vb4 (`t != u`, t unbounded) fail the same way, vb2 (`b <-> t > 3` with t bounded by another constraint) compiles. Parasol itself still answered u1 (unbounded `x * y = 12`, minimise `x + y`) in 1 s.
- Floats: f1 (`minimize x`, `var 0.0..10.0`) and f2 (satisfy, same var) print `Check failed: float_objective_ct != nullptr` from CP-SAT and no solution in 25 s / 100 s.
- Run (scratch e.mzn: cumulative with fixed durations, all_different, table, reified bounds, bool2int sums, linear objective, increasing, lex_lesseq, bounded domains, sum implied): Parasol `_objective = 9` = Gecode's `9`; compiled for each member it keeps `fzn_cumulative`/`pumpkin_cumulative`/`picat_cumulative`, an all_different and table global in cp-sat, choco, pumpkin, picat, yuck, and none in dexter and gurobi.
- API forms: scratch all.mzn (every form of the API list, plus `disjunctive` on its own variables): Parasol `_objective = 26`, final solution re-printed through `minizinc --solver gecode all.mzn sol.dzn` as `19 [3, 4, 1, 2] [2, 1, 0, 0] [1, 3, 0] [3, 1, 4, 2]` (tot, xs, s, s2, succ), and Gecode alone finds the same optimum (tot 19). Semantics tests: `output "hello"` not printed; a `var int: d = ...` and an unannotated variable after one `:: add_to_output` are not printed; 2-D `g` prints as `g =\n[| 0, 6, 5\n| 4, 8, 7\n|];`; `-t 2000` on a 45-variable two-row subset-sum (hard.mzn) ran until killed at 25 s; `-a` accepted and one solution; `-n 3` -> `Unrecognized option`; `--output-mode json` rejected; unsatisfiable -> `=====UNSATISFIABLE=====`; satisfaction -> first solution, no `==========`; `var set of 1..5` with `card(s) = 3` -> `s = 1..3;`; values of 6*10^9 handled (b1).

## Claims check
1. all_different/table/cumulative stay global in CP-SAT, Choco, Pumpkin, Picat, Yuck: confirmed (matrix and e.mzn FlatZinc). Dexter and Gurobi decomposed: confirmed (no global constraint in either file). "Pumpkin also has disjunctive but decomposes most other globals": confirmed (its mznlib holds four fzn_ files; every other global tested compiled to plain constraints).
2. `sum(w[i]*x[i])` becomes one `int_lin_le`/`int_lin_eq` in every member: confirmed (lin.mzn, all seven).
3. Unbounded `var int` in `!=` or `<->` with a variable fails flattening in the Gurobi member: confirmed (error text above); original wording "solver-dependent range" from the dcp-parasol skill: dropped (not checked).
4. `var float` gives no answer, CP-SAT aborts: confirmed (f1, f2 logs); "few members take floats": dropped.
5. `lex_lesseq` global in CP-SAT, Choco, Picat, Yuck: confirmed (matrix lex and e.mzn); `increasing` global claim: dropped (CP-SAT compiles it to a `<=` chain, Choco/Picat/Yuck keep it; bullet now names only lex_lesseq).
6. "each member flattens the model with its own library": confirmed (info log, one compilation per member; different FlatZinc per member).
7. Implied `sum(bs) = k`: no internals claim, kept as a construct. Search annotations bullet: dropped (not verifiable which member honours them).
Counts: 6 confirmed (1, 2, 3, 4, 5-lex, 6), 1 rewritten (increasing in 5 reduced to lex_lesseq only), 3 dropped (solver-dependent range, few members take floats, search annotations), 1 construct-only (implied).

## Verification run (card example)
Parasol prints DZN and never the `output` item, so the item is run by MiniZinc over the proven solution:
```
docker run --rm --network=none -v $PWD:/w --user 65534 -e HOME=/tmp --entrypoint sh dcp-eval/parasol_minizinc:v1 -c 'cd /app; minizinc --solver org.psp.parasol -p 8 /w/k.mzn | tee /tmp/p.out; grep -E "^[a-z]" /tmp/p.out | grep -v "^_objective" > /tmp/sol.dzn; minizinc --solver gecode /w/k.mzn /tmp/sol.dzn | head -1'
x = [false, true, true];
_objective = 22;
----------
==========

22 [false, true, true]
```

2026-12-09: the example names its objective `objective` and its output item prints one JSON object of the declared output only. Run in its dcp-eval image: Parasol `x = [false, true, true]; _objective = 22;`, Gecode `{"x": [false, true, true]}`; MiniZinc 2.9.7.
