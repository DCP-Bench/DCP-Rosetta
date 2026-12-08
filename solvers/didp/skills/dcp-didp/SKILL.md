---
name: dcp-didp
description: "Domain-Independent Dynamic Programming (DIDP): model a combinatorial optimisation problem as a DP recursion (states, transitions, base cases, dual bounds) and solve it with heuristic search such as CABS. Python: didppy (import didppy). Use when writing, debugging or explaining DIDP, DyPDL or didppy models, e.g. for sequencing, routing, scheduling or knapsack-like problems."
license: Apache-2.0
compatibility: Python 3.8+ with didppy (pip install didppy; wheels for Linux, macOS, Windows). MIT/Apache-2.0 open source, no licence needed. Integer costs are 32-bit.
metadata:
  domain: constraint-programming
  solver: didp
  paradigm: dp
  interfaces: "python"
---

# DIDP (Domain-Independent Dynamic Programming)

DIDP solves problems written as a **dynamic programming recursion** in DyPDL: a *state*
(state variables with a target, i.e. initial, value), *transitions* that change the state
and add to a cost, and *base cases* where the recursion stops. The solver searches the state
graph for the cheapest (or most valuable) path from the target state to a base state. There
are no decision variables: **the answer is the sequence of transitions**, and any values you
need afterwards (an assignment, a schedule, a tour) are read off that sequence. The quality
of a model is decided by how small the state is and how tight its **dual bound** is.

## Pick an interface

Read this file and the one interface below that matches the language.

| | Python |
|---|---|
| Read | [interfaces/python.md](interfaces/python.md) |
| Package | `didppy` |
| Solvers | CABS, CAASDy, ACPS, APPS, CBFS, DFBB, DBDFS, LNBS, DDLNS, BreadthFirstSearch, ExpressionBeamSearch, WeightedAstar, ForwardRecursion, Labeling |

Other bindings (the Rust crates `dypdl` and `dypdl-heuristic-search`, and the YAML-DyPDL
command-line solver `didp-yaml`) are not covered yet.

## Contents
- [Modelling](#modelling)
- [Solving](#solving)
- [All solutions](#all-solutions)
- [Common issues](#common-issues)
- [Further reading](#further-reading)

## Modelling

Write the recursion first, on paper: what a state remembers, which choices lead out of it,
what each costs, when it stops. Then translate:

| DP concept | DyPDL |
|---|---|
| a finite set of things (items, cities, jobs) | **object type** with a number of objects `0..n-1` |
| "the current item / the last city" | **element variable** over an object type |
| "the jobs already done / cities left" | **set variable** over an object type |
| a counter, time, load | **integer variable** (or float) |
| a quantity where more (or less) is never worse | **resource variable**: enables dominance between states that differ only there |
| input data | **tables** (1-D to 3-D, or a dict for more), indexed by element variables and constants |
| a value derived from the state | **state function**: computed once per state and shared |
| a choice | **transition**: name, preconditions, effects, cost |
| the end of the recursion | **base case**: conditions, optional cost |
| a condition every state must satisfy | **state constraint** |
| a bound on the remaining cost | **dual bound**: lower bound (minimisation) or upper bound (maximisation) on the cost from a state to a base case |
| a transition that is always right when applicable | **forced transition** |

Rules that hold in every binding:

- **Costs are combined along the path.** A transition's cost is written with the cost of
  the rest of the path, `state_cost`: `x + state_cost` for a sum objective,
  `max(x, state_cost)` for a bottleneck objective. CABS and most other solvers need every
  transition in one such form (`+`, `*`, `max` or `min`) with `x` independent of
  `state_cost`, and the solver told the operator (`+` is the default).
- **Preconditions and effects read the current state.** All effects of one transition are
  computed from the state before it, simultaneously.
- **Make progress.** Every transition should move the state towards a base case (an index
  increases, a set shrinks), so the state graph is acyclic; with states reachable at
  different depths, CABS also needs `keep_all_layers=True`.
- **The dual bound must be valid.** A bound that overestimates the remaining cost of a
  minimisation (or underestimates the remaining value of a maximisation) can prune the
  optimum, and the solver still claims optimality. `0` is valid for any non-negative
  minimisation, but the bound decides how fast optimality is proven: give the tightest valid
  one you can (cheapest remaining arcs, remaining value, remaining work). Relaxations make
  strong bounds: a minimum spanning tree over the cities still to connect (routing; often
  orders of magnitude faster than cheapest arcs alone), a fractional knapsack (packing). Several dual bounds may be added;
  the tightest one is used. The bound is on the value of the *rest* of the path, combined
  with the path so far by the cost operator: with `max` costs it bounds the largest cost
  still to come (e.g. the remaining work on the busiest machine, for a makespan).
- **Resource variables are a promise**: `less_is_better=True` means a state with a smaller
  value and otherwise the same is never worse. A false promise loses solutions. An amount
  that must end at an exact value (a remaining sum that must reach exactly 0) is not a
  resource: there a smaller value can be worse.
- **Indices are 0-based.** Element values are non-negative (unsigned): `e - 1` on `0` wraps
  around, it does not become `-1`. An element variable may hold any non-negative value
  (`i == n` as an end marker is fine); only *using* it as a table index or set element
  beyond the object count fails, so guard such lookups with a precondition.
- **Integers are signed 32-bit**, in state variables as in costs, and wrap around silently.
  `%` and `//` truncate towards zero (`-7 % 3` is `-1`, `-7 // 2` is `-3`), unlike Python.
- **Satisfaction problems** keep the default transition cost (the path cost stays 0); then
  every path to a base case is optimal, the first one found is returned and reported as
  optimal. With no objective there is no bound to prune with, so prune with **state
  constraints** that reject states which can no longer reach a base case (the weight left
  exceeds the room left, the slack is used up), and order interchangeable choices.

**Readable models.** Write for a student reading the model for the first time, in the
words of the problem statement, not of the API:

- a docstring or opening comment that states the problem and the DP idea (what a state is);
- a comment on each input field, saying what it holds (`weights[i]: the weight of item i`);
- a comment on each state variable, saying what it means (`unvisited: the cities still to visit`);
- a comment on each transition family, the base case and the dual bound;
- the plainest expression that says it: tables summed over sets (`table[set_var]`), state
  functions, transition names that carry their parameters (`f"visit {j}"`).

**The objective is the problem's own value.** The cost of the path is the objective: state
it exactly as the problem defines it, in its direction (`maximize=True` for a maximisation),
with no scaling and no constant left off; a constant goes into the base case cost or the
first transition. Never negate a maximisation into a minimisation. Costs must fit in a
signed 32-bit integer; beyond that they wrap around silently.

## Solving

| Outcome | Meaning |
|---|---|
| proven optimal | a solution, `is_optimal` true |
| solution found, optimality not proven | a solution, `is_optimal` false (time limit, `time_out` true) |
| proven infeasible | no solution, `is_infeasible` true |
| unknown | no solution, neither flag (time limit hit before any solution) |

Default solver: **CABS** (complete anytime beam search). It finds a first solution fast,
improves it, and proves optimality when its beam no longer needs pruning; it is
memory-frugal and can use several threads. CAASDy (A*-like) often proves optimality faster
but returns nothing before that and uses more memory; ACPS and APPS are anytime
alternatives with more memory; LNBS finds good solutions quickly when the dual bound is
weak. Every solver takes a time limit and returns the best solution and bound so far.
Details: [solver selection](https://didppy.readthedocs.io/en/stable/solver-selection.html)

## All solutions

DIDP returns **one** solution per search; it has no built-in enumeration of all solutions
or all optimal solutions, and no way to forbid a found transition sequence. Anytime solvers
(`search_next`) return a sequence of *improving* solutions, which are not all solutions.

To enumerate, partition the search yourself (Lawler-style): solve; for the solution
`t1 ... tk` found, the remaining solutions are those that agree with it on `t1 ... t(d-1)`
and differ at step `d`, for each `d`. Solve each part by starting the model in the state the
prefix leads to (change the target state) and forbidding `td` there (a precondition on that
state), and recurse on every solution found. Each solution is found exactly once as long as
two different transition sequences never encode the same answer. For all *optimal*
solutions, solve once for the optimum `V`, then keep only parts whose optimum is still `V`.

## Common issues

| Problem | Likely cause | Fix |
|---|---|---|
| Wrong "optimal" cost with a max/min objective | solver left on the default `+` operator | pass the operator matching the cost form ([Solving](#solving), interface file) |
| Optimum missed, still reported optimal | invalid dual bound or resource-variable preference | check the bound's direction; drop the bound or the resource flag to test |
| Search never ends / runs out of memory | state graph with cycles or huge state; weak dual bound | make every transition progress; derive values with state functions instead of storing them; add a tighter dual bound |
| Very large or negative cost | 32-bit integer overflow | rescale only if the problem allows it; otherwise use a float cost model |
| No solution found, though one exists, with a resource variable | the variable must reach an exact value, so a smaller value is not always better | make it a plain integer variable |
| Satisfaction model times out | nothing prunes dead-end states | state constraints on what can still be reached; a stage order that fixes choices early; symmetry breaking |
| Model "infeasible" although a solution exists | base case never reachable: a precondition too strong, or a base case condition on a value the transitions never reach | evaluate the base case, preconditions and state constraints on a hand-built state ([interface file](interfaces/python.md#debugging)) |

## Further reading

- Documentation: https://didppy.readthedocs.io/en/stable/ (tutorial, advanced tutorials, debugging guide)
- API reference: https://didppy.readthedocs.io/en/stable/api-reference.html
- Example models: https://github.com/domain-independent-dp/didp-rs/tree/main/didppy/examples
- Project site and papers: https://didp.ai/
