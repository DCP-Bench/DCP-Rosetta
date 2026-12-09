# Efficient modelling evidence: highs_cpp

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

# highs_cpp notes
All constructs already verified in modelling-evidence/highs_cpp.md (scratch_highs_cpp/t.cpp: one-hot, per-value all-different, max, abs, implication; fix_highs_cpp/t.cpp: AND, symmetry row, big-M). No construct changed, no new run.
Effect claims are standard MIP/LP knowledge (HiGHS is LP-based branch and cut, https://ergo-code.github.io/HiGHS/stable/):
- Tight bounds/small big-M: weaker LP relaxation with large M (generic MIP theory).
- One-hot: assignment rows are LP-tight vs big-M disjunctions (generic).
- max/abs: m, d are continuous columns (addVar without changeColIntegrality), so no binaries.
- Objective: linear costs are the LP objective directly (changeColCost).
- Symmetry: ordering rows cut permuted solutions (generic B&B).
- Implied rows/columns: valid extra rows tighten LP; fewer columns = smaller LP.

## Claims check
- HiGHS is LP-based branch and cut: docs https://ergo-code.github.io/HiGHS/stable/ (only in opening line) - confirmed (docs).
- addVar(lb,ub), changeColCost exist: /opt/highs/include/highs/Highs.h lines 1118, 1007 - confirmed.
- Big-M weakens LP relaxation; one-hot rows tight; implied rows tighten: generic MIP theory, not engine internals - confirmed (generic).
- max/abs linearisations need only continuous columns: modelling fact (addVar default continuous) - confirmed.
- "costs go straight into the LP bound" - rewritten to "form the LP objective, so the relaxation bound reflects them".
- "remove permuted copies from the branch-and-bound tree" - rewritten to "forbid permuted copies of a solution" (no internals).
- Counts: confirmed 4, rewritten 2, dropped 0. No idiom changed, no rerun needed.

## Earlier evidence (r20 Modelling section, replaced)

# highs_cpp sources
- All bullets: old (83dcfc909) section kept where good; r19 w0 diagnosis showed no modelling-class failures (failures: data ids, output size, optimality-proof timeouts), so advice is generic MIP levers.
- Verified: scratch_highs_cpp/t.cpp compiled in localhost/dcp-eval/highs_cpp:v1 (g++ -I/opt/highs/include/highs ... /opt/highs/lib/libhighs.a) and run; it combines one-hot + x=Σv·y, per-value all-different, strict a<b row, max (m>=x), abs (d>=±(a-b)), implication row e+(emax-k)b<=emax with b=1 forced. Output: "Optimal x=120 m=2 d=1" (correct).
- Not run individually: AND linearisation, disjunctive big-M, tour order rows, symmetry rows (standard MIP; same addRow construct).
- "Objective as one bounded variable" comes from r19 A2 hypothesis (unverified effect).

## Fix pass
- Changed: tour idiom now complete (order var bounds [1,n-1] for non-start nodes, M=n-1, rows only for i,j != start); symmetry row now `<= 0` (strict `<= -1` only when values must differ); strict `a < b` marked integers.
- Verified: fix_highs_cpp/t.cpp in localhost/dcp-eval/highs_cpp:v1 (g++ -I/opt/highs/include/highs t.cpp /opt/highs/lib/libhighs.a). Output: "tour 24 brute 24" (5-node MTZ vs brute force); "z=1 x=33 s1=4 s2=0 obj=3" (AND, x0<=x1 with tie forced 3,3, disjunction big-M M=7, all correct).
- No performance claims present; none added.

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `22 011 (g++ with /opt/highs/lib/libhighs.a -lpthread)`.
