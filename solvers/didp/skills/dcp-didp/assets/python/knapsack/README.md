# Knapsack (maximise, JSON input)

**Problem:** 0/1 knapsack read from a JSON file, 4 items, capacity 5.
**Shows:** `Model(maximize=True)`, element and resource variables, tables, two transitions per stage, an upper dual bound, reading the chosen transitions back, sizes taken from the data file.
**Run:** `python model.py data.json`
**Expected:** `Objective: 23`
**Expected:** `Packed: [0, 1, 3]`
