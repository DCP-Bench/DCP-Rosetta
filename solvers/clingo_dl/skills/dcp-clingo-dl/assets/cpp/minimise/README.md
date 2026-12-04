# Single machine makespan (minimise)

**Problem:** three tasks with release times on one machine; minimise the finishing time of the last one.
**Shows:** minimising a difference-logic variable with a loop: solve, read the variable with `clingodl_lookup_symbol` and `clingodl_assignment_get_value`, ground a strictly better bound, repeat until unsatisfiable.
**Run:** `g++ -std=c++17 -O1 model.cpp -o model -lclingo-dl -lclingo && ./model`
**Expected:** `Makespan: 9`
