# Single machine with release times and a deadline (satisfy)

**Problem:** four tasks with release times and durations on one machine, all finished by a deadline.
**Shows:** difference constraints against the zero node (`0 - x`, `x - 0`), a choice of order per pair, the create, register, rewrite, ground, prepare, solve sequence, reading the assignment.
**Run:** `g++ -std=c++17 -O1 model.cpp -o model -lclingo-dl -lclingo && ./model`
**Expected:** `Satisfiable: true`
**Expected:** `Valid: true`
