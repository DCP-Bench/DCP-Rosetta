# Efficient modelling evidence: gecode_cpp

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Notes gecode_cpp
- Globals: one propagator each per Gecode reference (https://www.gecode.org/doc-latest/reference/); pairwise expr BoolVar claim: minimodel expr(*this, ...) returns a BoolVar (evidence r19 timeouts for pairwise reification).
- IPL_DOM vs IPL_DEF: Gecode IntPropLevel docs (IPL_DEF default = value/cheap; IPL_DOM domain consistent); IPL_BND bounds. Compiled and ran: scratch_gecode_cpp/m.cpp (distinct IPL_DOM, linear IPL_BND, unary, cumulative, rel LQ, branch with INT_VAR_SIZE_MIN, INT_VAR_AFC_SIZE_MAX + INT_VAL_SPLIT_MIN, BAB). Output: `10 {0, 1, 2} {2, 1, 0}`. Command: g++ -std=c++17 m.cpp -lgecodesearch -lgecodeminimodel -lgecodeint -lgecodekernel -lgecodesupport in localhost/dcp-eval/gecode_cpp:v1.
- Linear single propagator / aux IntVars for nonlinear: MiniModel docs (linear expressions posted as one linear; mult/div/mod/abs via aux vars); not separately measured.
- Tight domains, symmetry, implied: from previous verified evidence (r20).
- Search heuristics: definitions in Gecode reference (INT_VAR_SIZE_MIN, INT_VAR_AFC_SIZE_MAX).

## Claims check
- "each post one propagator" (distinct/circuit/element/extensional/cumulative/unary): circuit post (int/circuit/val.hpp, dom.hpp) calls Distinct::prop_val inline plus its own propagator, so not one; rewritten to "are global constraints".
- "pairwise expr/rel || adds BoolVar and propagator per pair": not verified in source; dropped, kept only the preference for globals.
- "IPL_DOM prunes more than default": confirmed, /usr/include/gecode/int.hh distinct doc ("value (IPL_VAL, default) ... domain (IPL_DOM)").
- "IPL_BND on linear is cheaper": not verified; rewritten to "requests bounds propagation only".
- "linear is one propagator; * / % abs post auxiliary IntVars": not verified in source here; rewritten to the construct advice, internals dropped.
- Tight domains/symmetry/implied/search bullets: no internals claimed; the "smallest domain" definition of INT_VAR_SIZE_MIN is its documented meaning.
- Changed text not re-run: only prose changed; all code idioms unchanged and previously compiled (scratch_gecode_cpp/m.cpp).

## Earlier evidence (r20 Modelling section, replaced)

# gecode_cpp modelling section: sources and verification
Scratch: <r-dir>/r20/scratch_gecode_cpp/t.cpp, g.cpp; compiled and run in localhost/dcp-eval/gecode_cpp:v1 (g++ -std=c++17, -lgecode*).
- Domains: IntSet(IntArgs) var constructor compiled and ran (d=1). Kept from old section.
- Structure: circuit with cost + total ran, optimum 11 on a 4-node matrix (succ {1,2,3,0}). distinct IPL_DOM (140 uses in accepted models), extensional+DFA ran (z {1,0,1}), cumulative ran. count(xs, occ, vals): first test returned no solution; g.cpp with x[0]==0 and vals {1,2} gives "none" while unconstrained gives sat, so the values list is closed (every x must be in it); with all values listed it ran (occ {1,1,1,0,0,0}). The "reified expr per pair" avoidance is from r19 steiner/big_bang2 timeouts (pairwise reification over triples).
- Lookups: element(IntArgs row, idx, res) ran per row; 34 uses in accepted models.
- Symmetry: rel(xs, IRT_LE) and lex(xs, IRT_LQ, ys) ran; r19 big_bang2 and steiner timeouts lacked cross-item ordering.
- Implied: linear(*this, xs, IRT_EQ, k) is the plain BoolVarArgs/IntVarArgs form (card API lists linear); compiled and ran (g.cpp, sat).
- Search: branch per array with INT_VAR_SIZE_MIN/INT_VAL_MIN ran for 10 arrays; matches 132/187 uses in accepted models; r19 rcps stall (objective with default branching).

## Fix pass
Combined program <r-dir>/r20/fix_gecode_cpp/m.cpp (circuit+cost, distinct, count with all values, DFA extensional, rel LQ on xs/perm, element with bounded idx, linear EQ, per-array branch + BAB) compiled in localhost/dcp-eval/gecode_cpp:v1 (g++ -std=c++17 -lgecodesearch -lgecodeminimodel -lgecodeint -lgecodekernel -lgecodesupport) and run. Output: `succ {1, 2, 3, 0} total 9 xs {0,0,0,0} occ {4,0,0} perm {1,2,3} bits {0,0,0,1,0,1} d {4,7} res 7` (all correct: bits match 0*1 0+ 1 0*, res=row[2]).
Changes: (1) symmetry `IRT_LE` -> `IRT_LQ` (ties allowed; LE noted only when ties impossible). (2) Lookups: idx declared with bounds 0..n-1; dropped unevidenced "not a computed flat index" comparison. (3) "avoid reified expr" reworded to "is the weak form" (no performance claim beyond r19 timeouts).
Final wc -m trimmed slightly (wording only).

2026-12-09: the example now builds the model in a function (C++: constructor) from its data, then solves and prints. Run in its dcp-eval image: `22 {0, 1, 1}` (g++ -std=c++17 -lgecode*).
