# Latest possible start (maximise)

**Problem:** three tasks in a chain with a deadline; how late can the first one start?
**Shows:** maximising a difference-logic variable: the same loop as minimising, with a strictly larger lower bound each round; the variable is tied to a start time by a constraint.
**Run:** `g++ -std=c++17 -O1 model.cpp -o model -lclingo-dl -lclingo && ./model`
**Expected:** `Latest start: 11`
