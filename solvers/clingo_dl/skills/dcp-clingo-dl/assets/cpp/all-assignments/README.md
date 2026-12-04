# Every assignment, not only every answer set (all solutions)

**Problem:** two integer variables in 0..2 with x <= y; list every pair of values.
**Shows:** one answer set can carry many assignments and clingo-dl reports one of them; to list the others, add a nogood over the values after each solution (an integrity constraint of `&diff ... = value` atoms in a new `#program` part, added through the builder and grounded) and solve again.
**Run:** `g++ -std=c++17 -O1 model.cpp -o model -lclingo-dl -lclingo && ./model`
**Expected:** `Solutions: 6`
