# Travelling salesperson (minimise)

**Problem:** 5-city TSP from city 0.
**Shows:** a set variable for the cities left, an element variable for the current city, one transition per city with its index in the name, two lower dual bounds (a table summed over a set, and a minimum spanning tree over the cities still to connect), decoding a tour from transition names.
**Run:** `python model.py`
**Expected:** `Objective: 19`
