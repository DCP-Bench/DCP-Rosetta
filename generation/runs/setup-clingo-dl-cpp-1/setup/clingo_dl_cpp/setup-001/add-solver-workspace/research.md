# Research: clingo-dl, C/C++ interface

The solver itself is covered by the workspace of the Python interface (`generation/runs/setup-clingo-dl-asp-1/.../research.md`); this file answers the rows that differ for C++. "verified" means run in the image `dcp-eval/clingo_dl_cpp:v1` or the scratch image of the same packages (probes in `probes/`).

| Topic | Answer |
|---|---|
| Identity | C API of the theory, `clingo-dl.h` (`clingodl_*`), used with clingo's C++ API (`clingo.hh`). The library is `libclingo-dl`, a shared library beside `libclingo`. The upstream application (`clingo-dl` binary) is built on the C++ internals, not on this API. |
| Install | conda-forge `clingo-dl` 1.5.1 (+ `clingo` 5.8.3): `libclingo.so`, `libclingo-dl.so`, headers, CMake packages `Clingo` / `ClingoDL` (targets `libclingo`, `libclingo-dl`), `clingo` and `clingo-dl` binaries. Source: cmake against an installed clingo; the library builds (verified, 7 s). The pip wheels carry the headers but their `.so` files are Python extension modules (verified: `_clingo` exports the C API, `_clingodl` needs its symbols): not a supported way to link. Source: INSTALL.md of the v1.5.1 tarball. |
| Verify | the quick start in `interfaces/cpp.md` (compiled and run, verified). |
| Solve | `clingodl_create`, `clingodl_register`, rewrite through `AST::ProgramBuilder` + `clingodl_rewrite_ast`, `ground`, `clingodl_prepare`, `solve` with a handler calling `clingodl_on_model`, `clingodl_assignment_*` (verified). |
| Gotchas (C++ only) | the AST callback hands a borrowed reference: `clingo_ast_acquire` before `AST::Node{ast}`, else heap corruption/segfault (verified); the libstdc++ of the system compiler must not shadow the one beside libclingo (`CXXABI_1.3.15` link error, verified); `ctl.solve({}, ...)` is ambiguous; a syntax error needs a logger on `AST::parse_string` to show its position; a non-difference `&diff` surfaces at the first solve (also in Python: the Python skill said "while the program is added", corrected). |
| Objectives | no optimiser in the C API either (`clingo-dl.h` read in full); bound loop as in Python (verified); `optN` and `#maximize` negation (verified in C++). |
| Existing skill | none (see the Python interface's research); this adds an interface to `dcp-clingo-dl`. |
