---
name: dcp-cpoptimizer
description: Model constraint and scheduling problems with IBM ILOG CP Optimizer (CP Optimizer, the constraint programming engine of CPLEX Optimization Studio). Use when asked to write a CP Optimizer model, to choose or check its interface, its solving and enumeration behaviour, or its statuses, or to port a model to or from CP Optimizer.
compatibility: CP Optimizer 22.x (CPLEX Optimization Studio). The Community Edition ships in the cplex wheel and is size-limited; the full edition needs a licence.
metadata:
  solver: cpoptimizer
  paradigm: cp
---

# CP Optimizer

CP Optimizer is IBM's constraint programming engine: integer and Boolean variables, interval
and sequence variables for scheduling, global constraints, and optimisation over an
objective. The models here are CP models, solved by search with propagation.

## Interfaces

| Interface | Use it when | Entry |
| --- | --- | --- |
| Python (`docplex.cp`) | writing Python models of CP Optimizer | [interfaces/python.md](interfaces/python.md) |

Only the Python binding is covered here. The `docplex.mp` package is a different API over
CPLEX (MIP); do not mix its calls with `docplex.cp`.

## Concepts that hold in every binding

- **Variables.** Integer and Boolean variables have finite domains; keep domains tight, since
  search cost follows them. Interval and sequence variables model scheduling.
- **Constraints** are posted to the model, not solved on their own. A variable that no
  constraint mentions is not part of the model the solver sees: post a constraint on every
  variable whose value you want to read.
- **Objectives.** One `minimize` or `maximize` on an expression. Without one the model is a
  satisfaction problem.
- **Solve statuses.** `Optimal` means a solution with the optimum proven. `Feasible` means a
  solution was found but optimality was not proven when the limit hit. `Infeasible` means no
  solution exists. `Unknown` means no conclusion within the limit.
- **Limits.** Time, solution, fail and choice-point limits stop search; they are set through
  the solver's parameters, not the model.

## Working method

1. Write the model with the interface's API; give every value you want to read back its own
   named variable.
2. Solve once and check the status before reading values. Read values only from a solution.
3. For enumeration, rebuild or extend the model with a no-good over the variables you read
   per solution found; CP Optimizer does not enumerate a second solution of the same model
   in general, so the rebuild is the reliable route.
4. For optimisation, prove the optimum before reporting it: status `Optimal`, not just a
   solution.

## Gotchas

- Expressions are not values. A linear expression of variables is read as its value only
  through the solver after the solve; declare it as a variable tied to the expression when
  you need its value directly.
- A global constraint's arguments have fixed kinds (array of variables, constant tuples):
  check the signature before posting.
- Community Edition size limits apply to the model it solves; see the interface page.

## Sources

Read [sources.md](sources.md) for the documentation and the version each claim came from.
