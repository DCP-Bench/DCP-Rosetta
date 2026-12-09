# Efficient modelling evidence: ortools_cp_sat_cpp

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Claims: globals native (CP-SAT docs, developers.google.com/optimization/cp; cp_model.proto has dedicated constraint messages for each); linear constraints go to the LP relaxation, nonlinear (int_prod, int_mod, abs) are separate propagators needing auxiliary vars (CP-SAT docs/proto, kept descriptive); OnlyEnforceIf = enforcement literal on constraint (proto enforcement_literal), optional interval via presence literal. Symmetry/implied/tight domains: general CP knowledge, from old verified bullets.
Verification (new/changed constructs: AddExactlyOne, AddMaxEquality, AddAutomaton, AddNoOverlap with optional interval, OnlyEnforceIf on AddEquality with WeightedSum): scratch_ortools_cp_sat_cpp/t.cpp, cmake build in image via podman --entrypoint sh; output `4 3` (OPTIMAL).

## Claims check
1. Globals (AllDifferent, Circuit, NoOverlap, Cumulative, Element, Table) are dedicated constraints: confirmed, ConstraintProto cases kAllDiff/kCircuit/kNoOverlap/kCumulative/kElement/kTable in /opt/ortools/include/ortools/sat/cp_model.pb.h (~l.7256-7274). Rewritten as "one dedicated constraint in the CP-SAT model" (presolve may expand).
2. ExactlyOne / WeightedSum feed the LP: ExactlyOne confirmed (kExactlyOne, AppendExactlyOneRelaxation in linear_relaxation.h l.93); linear: AppendLinearConstraintRelaxation (l.137). Rewritten to "have LP relaxations".
3. Multiplication/Abs "auxiliary variables with weak bounds": not confirmed (int_prod has a cut generator, linear_relaxation.h l.163) -> rewritten to descriptive advice, no internals.
4. Optional interval switched off by one literal: confirmed, cp_model.h l.545-547 (interval supports a single enforcement literal).
5. Tight domains, symmetry, implied constraints: no engine-internals claims.
Counts: confirmed 3 (1,2,4 partly rewritten), rewritten 3, dropped 0.

## Earlier evidence (r20 Modelling section, replaced)

# Sources for ortools_cp_sat_cpp Modelling section
No r19 lead exists for this solver. Basis: the old (83dcfc909) section, kept and trimmed; accepted models (164) mostly use AddEquality/AddAllDifferent/AddMultiplicationEquality (32 uses, Boolean-times-value case) with few AddCircuitConstraint (3), AddElement (17), AddAllowedAssignments (3), AddInverseConstraint (1).
Verification: one scratch program (scratch_ortools_cp_sat_cpp/t.cpp) containing every construct (Domain::FromValues in NewIntVar, Complement forbidden differences, circuit with self-loop arc and arc-literal cost, AddElement with int64 vector, OnlyEnforceIf Boolean*value and channel, AddAllowedAssignments/AddTuple, AddAllDifferent + AddLessThan symmetry, AddInverseConstraint, Sum equality) built via CMake find_package(ortools) in the image and run: output `4 6 x=4 y=6 p=7 z=3 q=135` (status 4 = OPTIMAL, all constraints satisfied).
Per bullet: Domains/Structure/Lookups/Symmetry/Implied all covered by that run. NoOverlap/Cumulative/Automaton named from the card API list (not run). No Search bullet: CP-SAT's own search is rarely beaten by AddDecisionStrategy.

## Fix pass
Changes: (1) Lookups: AddElement index now bounded `Domain(0, size - 1)`; dropped "not AddMultiplicationEquality" (unbacked comparison) and replaced the two-line Boolean*constant with `AddEquality(p, 7 * b)` (run, p=7 for b=1; old OnlyEnforceIf form also still ran, p2=0 for b2=0). (2) Symmetry: strict `AddLessThan` replaced by `AddLessOrEqual` (ties allowed), strict only if items must differ. (3) Structure: NoOverlap/Cumulative were previously not run; now run with `NewFixedSizeIntervalVar`, `AddNoOverlap({i1,i2})`, `cu=AddCumulative(2); cu.AddDemand(i,1)`; circuit/table/inverse idioms made complete (`c = AddCircuitConstraint()`, `AddAllowedAssignments({x,y})`). Domains/Implied unchanged.
Verify: combined program fix_ortools_cp_sat_cpp/t.cpp (all constructs in one model, plus makespan via AddMaxEquality) built with CMake find_package(ortools) in localhost/dcp-eval/ortools_cp_sat_cpp:v1 (podman --entrypoint sh). Output: `4 12 x=4 y=6 p=7 p2=0 z=3 q=135 s=030` (status 4 OPTIMAL; x,y in table and forbidden-difference ok; q ascending sum 9; s1=0,s2=3 no-overlap, cumulative cap 2 ok).
Final trim: removed 'not position variables...' and AddLessThan parenthetical for length (wc -m 1100 limit).

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `22 011 (CMake, find_package(ortools))`.
