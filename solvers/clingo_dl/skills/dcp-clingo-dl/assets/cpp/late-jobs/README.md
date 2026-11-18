# Fewest late jobs (clingo objective with reified constraints)

**Problem:** five jobs with durations and due dates on one machine; minimise how many end after their due date.
**Shows:** a difference constraint in a rule body (reification: `late(J) :- &diff { ... } > ...`), a clingo `#minimize` over those atoms next to difference constraints, and `solve.opt_mode = optN` with the default one model, the last of which is the proven optimum.
**Run:** `g++ -std=c++17 -O1 model.cpp -o model -lclingo-dl -lclingo && ./model`
**Expected:** `(proven)`
**Expected:** `Matches brute force: true`
