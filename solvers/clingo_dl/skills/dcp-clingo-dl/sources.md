# Sources for `clingo-dl`

Existing skills: `npx skills find clingo-dl` and `"difference logic"` find none, and the clingo-dl repository ships no skill. The published `dcp-clingo` skill (Apache-2.0) covers plain clingo in Python: it is a **source** for the ASP-language facts repeated in `SKILL.md` (aggregates as sets of tuples, capital-initial variables, unsafe variables, `optN` with one model, `project = "show"`, 32-bit integers), each re-run here in the clingo-dl image. clingo-dl itself is a different API (a theory with its own atoms, assignment and optimisation story), so it has its own skill.

## Shared (SKILL.md)

Tested with clingo-dl 1.5.1 and clingo 5.8.3 (MIT licence), Linux, inside container images. The skill itself is unpinned.

- <https://github.com/potassco/clingo-dl> (README, CHANGES, INSTALL, `examples/pyclingo-dl.py`, `examples/taskassignment`) — what clingo-dl is, the `python -m clingodl` and `pyclingodl` entry points, the Python module, the changes between 1.x versions
- <https://github.com/potassco/clingo-dl/archive/refs/tags/v1.5.1.tar.gz> (sha256 `8c3863f156d30b1bd8abd53d43e78647d1df48bc162efc270a6e3cbf266289a8`) — read, not built: the theory grammar in `libclingo-dl/clingo-dl/parsing.hh` (operators `<=,>=,<,>,=,!=`, head and body atoms), the `clingodl_configure` keys in `libclingo-dl/src/clingo-dl.cc`, and the application's own optimiser in `app/lib/src/app.cc` (`--minimize-variable`, retractable bounds), which is not in the Python package
- <https://potassco.org/guide/> — Potassco guide, language and basics chapters


## The asp interface (Python)

Tested with the pip wheels, Python 3.12.11.

- <https://docs.potassco.org/clingo/python-api/current/clingo/theory.html> — `clingo.theory.Theory`: `register`, `rewrite_ast`, `prepare`, `on_model`, `assignment`, `lookup_symbol`, `get_value`, `has_value`, `configure`
- <https://docs.potassco.org/clingo/python-api/current/> — `Control`, `ProgramBuilder`, `SolveResult`, `assign_external`

Verified by running: the quick start; the register, rewrite, ground, prepare, solve sequence; `ctl.add` of `&diff` failing with `no definition found for theory atom`; `thy.configure` keys, and `invalid value` on a bad key or value; `thy.version()` giving `(1, 5, 1)`; the zero node `0` and the one-variable form `&diff { x } >= 1`; every comparison operator (`!=` and `=` included) in a head and in a body; reified body atoms and their negation (`late(J)`, checked against a brute force); theory-term arithmetic with ASP variables and tuple-term variables; a sum, a product and a decimal constant refused with `only constraints of form &diff {u - v} <= b are accepted`; a negative cycle unsatisfiable; unconstrained variables absent from the assignment; unbounded variables taking negative values; one assignment per answer set under `models = 0`; the bound loop ending in `UNSAT` with the proven optimum, and the same with externals so the optimum can be pinned and enumerated; `opt_mode = "optN"` with a `#minimize` over reified atoms, whose last model has `optimality_proven`; `exhausted` false after a run with one model; facts after a `#program` line landing in that part; `30000000002` reading as `-64771070`; `python -m clingodl` accepting model files and printing the assignment. The examples in `assets/` were run in the image with `scripts/check_assets.py`.

## The cpp interface (C++)

Tested with the conda-forge packages `clingo-dl` 1.5.1 and `clingo` 5.8.3, g++ 12.2, C++17, CMake 3.25, Linux, inside a container image.

- <https://github.com/potassco/clingo-dl/blob/master/libclingo-dl/clingo-dl.h> (in the v1.5.1 tarball above) and the installed `clingo-dl.h` / `clingo.hh` — the C API of the theory and clingo's C++ wrapper
- <https://potassco.org/clingo/c-api/current/> — clingo's C API and C++ API reference
- <https://github.com/potassco/clingo-dl/blob/master/INSTALL.md> — conda-forge install, build from source with CMake
- `app/lib/src/app.cc` of the tarball — how the command-line application builds a program with the C++ API and optimises a variable, which the library does not

Verified by running: the quick start; `conda-forge` giving `libclingo.so`, `libclingo-dl.so`, `clingo.hh`, `clingo-dl.h`, the CMake packages `Clingo` and `ClingoDL` (targets `libclingo`, `libclingo-dl`) and a `clingo-dl` binary; a build of the clingo-dl 1.5.1 sources against the installed clingo (the library builds); the pip wheels shipping the headers but only Python extension modules (the C API of clingo is exported by `_clingo`, `_clingodl` needs its symbols); a crash when the AST reference from the rewrite callback is wrapped without `clingo_ast_acquire`; the link error `undefined reference to ... CXXABI_1.3.15` with the system libstdc++ before the one beside libclingo; `ctl.solve({}, ...)` ambiguous, `SymbolicLiteralSpan{}` accepted; a syntax error giving only `syntax error` without a logger on `AST::parse_string`; the unsafe-variable message reaching the control's logger; a non-difference `&diff` accepted on adding, grounding and preparing and refused when the first solve starts (also in Python); `clingodl_configure` returning false for an unknown key with `invalid configuration key`; `30000000002` reading as `-64771070`; `opt_mode = optN` with one model requested ending in a proven model and the plain mode not proving; `#maximize` costs negated; `exhausted` false after a one-model satisfiable run; the bound loop and externals ending in the proven optimum; reified body atoms checked against a brute force (late-jobs). The examples in `assets/cpp/` were compiled and run in the image with `scripts/check_assets.py`.
