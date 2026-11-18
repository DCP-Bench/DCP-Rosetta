# Every order of three tasks (all solutions)

**Problem:** three tasks on one machine, a before c; list every possible order.
**Shows:** enumeration with the argument `0`: one model per answer set (the order atoms), each with one assignment; a circular order is pruned by the theory, not by a rule.
**Run:** `g++ -std=c++17 -O1 model.cpp -o model -lclingo-dl -lclingo && ./model`
**Expected:** `Orders: 3`
**Expected:** `Exhausted: true`
