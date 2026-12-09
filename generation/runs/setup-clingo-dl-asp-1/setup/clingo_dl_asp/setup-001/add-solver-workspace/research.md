# Research: clingo-dl

Answers to `skills/solver-setup/references/research.md`; "verified" means run in the image `dcp-eval/clingo_dl_asp:v1` (probes in `probes/`, assets in the skill).

| Topic | Answer |
|---|---|
| Identity | PyPI `clingo-dl` 1.5.1 (module `clingodl`, pulls in `clingo`). A solver: clingo plus a theory propagator for difference logic. Native interfaces: C library `libclingo-dl`, the C++ application, the Python module. Its docs use the application and `examples/pyclingo-dl.py`; the wheel ships only the Python module and `python -m clingodl`. Interface built: Python (the wheel). Source: https://github.com/potassco/clingo-dl (README, INSTALL) |
| Paradigm | ASP with difference constraints: `&diff { u - v } <= c`. Rules choose, the propagator times. |
| Licence | MIT, no key or account, no network at run time. Nothing to publish-term check. |
| Docs | No `llms.txt`. README, CHANGES, INSTALL, `examples/` in the repository; clingo Python API at https://docs.potassco.org/clingo/python-api/current/ (`clingo.theory.Theory`). |
| Install | `pip install clingo-dl`, binary wheels (manylinux, CFFI). Verified. |
| Verify | `ClingoDLTheory().version()` gives `(1, 5, 1)`; the quick start in `interfaces/asp.md` runs (verified: probes/p1.py). |
| Data input | Not an issue for ASP: the program is built from facts in Python (json module) |
| Variables | Integer variables only, as ground terms (`start(3)`, `(job,2)`), 32-bit; the zero node `0`. No reals (the `propagate`/`strict` options exist but not in the wheel's python config). |
| Constraints | Differences only. A sum, product, third variable or non-integer constant is refused ("only constraints of form &diff {u - v} <= b are accepted"). Operators `<= >= < > = !=`. Verified (p2). |
| Logic | Head atom: enforced when the body holds. Body atom: reified, its negation is enforced. Verified against brute force. |
| Solve | `register`, add via `ProgramBuilder` + `rewrite_ast`, `ground`, `prepare`, `solve(yield_=True, on_model=thy.on_model)`, `thy.assignment(model.thread_id)`. `ctl.add` of `&diff` fails with "no definition found for theory atom". |
| Objectives | clingo `#minimize`/`#maximize` (opt_mode optN, `optimality_proven`). **No variable minimisation in the package**: the application's `--minimize-variable` lives in `app/lib/src/app.cc` (read in the v1.5.1 tarball, sha256 8c3863f1...a8), not in Python. A bound loop with `#program upper/lower(v,b)` parts, or externals, replaces it. Verified. |
| All solutions | `models = 0`: one assignment per answer set; models differing only in numbers share atoms (nogood needed). Verified. |
| Parameters | Theory options through `thy.configure` (`propagate`, `add-mutexes`, `sort-edges`, `dl-heuristic`); invalid keys give "invalid value". |
| Errors | clingo logger messages (`<string>:3:1-9: error: ...`) and exceptions; `x :- .` gives "list index out of range" in the theory rewrite. |
| Reserved words | none beyond clingo's (`#`-directives); capital initials are variables. |
| Gotchas | 32-bit wraparound (`30000000002` reads `-64771070`); aggregates are sets of tuples; unconstrained variables absent from the assignment; free variables take negative values; facts after `#program` fall into that part; `exhausted` false after a one-model SAT run; aggregates cannot sit inside arithmetic. All verified. |
| Existing skill | `npx skills find clingo-dl` and `"difference logic"`: none. The repository ships no skill. The published `dcp-clingo` skill (plain clingo) is a **source** for the ASP-language facts, credited in `sources.md`; clingo-dl is a new standalone skill `dcp-clingo-dl`. |
