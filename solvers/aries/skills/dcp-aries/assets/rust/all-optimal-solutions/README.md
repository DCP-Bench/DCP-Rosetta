# Knapsack, all optimal solutions

**Problem:** items of weight and value 1..=5, capacity 5; list every selection with the optimal value.
**Shows:** prove the optimum, rebuild the model with `eq(value, best)`, then `enumerate` (a solver that has optimised cannot enumerate).
**Run:** `cargo run --release --quiet`
**Expected:** `optimal solutions: 3`
