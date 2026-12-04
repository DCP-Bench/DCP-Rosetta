# Tasks that do not fit (infeasible)

**Problem:** two tasks of 4 and 3 time units on one machine with a deadline of 6.
**Shows:** a proven "no solution": no model is yielded and `SolveResult::is_unsatisfiable()` is true; the contradiction is found by the difference-logic propagator, not by the rules.
**Run:** `g++ -std=c++17 -O1 model.cpp -o model -lclingo-dl -lclingo && ./model`
**Expected:** `Models: 0`
**Expected:** `Unsatisfiable: true`
