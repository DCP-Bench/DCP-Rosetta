# OR-Tools CP-SAT (C++) — C++17, lazy-clause-generation CP-SAT solver over integer and Boolean variables

## Minimal working example (knapsack)
```cpp
#include <iostream>
#include <vector>
#include "ortools/sat/cp_model.h"
#include "ortools/sat/cp_model_solver.h"
using namespace operations_research::sat;
int main() {
  CpModelBuilder model;
  std::vector<int64_t> values = {6, 10, 12}, weights = {1, 2, 3};
  int64_t capacity = 5;
  std::vector<BoolVar> x;
  for (int i = 0; i < 3; ++i) x.push_back(model.NewBoolVar());
  model.AddLessOrEqual(LinearExpr::WeightedSum(x, weights), capacity);
  model.Maximize(LinearExpr::WeightedSum(x, values));
  const CpSolverResponse r = Solve(model.Build());
  std::cout << r.objective_value() << " " << SolutionBooleanValue(r, x[0]) << SolutionBooleanValue(r, x[1]) << SolutionBooleanValue(r, x[2]) << std::endl;
}
```

## API
- **Decision variables:** `model.NewIntVar(Domain(lb, ub))` (needs `using operations_research::Domain;`); `Domain::FromValues({1, 4, 7})` (`.Complement()`); `model.NewBoolVar()`; `model.NewConstant(c)`; `b.Not()` (negated literal, for BoolVar only); `x.index()`. Expressions: `LinearExpr e = 2 * a + b - c; e += x;` (int64 coefficients; `BoolVar`s too); `LinearExpr::Sum(vars)`; `LinearExpr::WeightedSum(vars, coeffs)`. `vars` is a `std::vector<IntVar>` or `std::vector<BoolVar>`; constraints taking `LinearExpr` spans need a `std::vector<LinearExpr>`
- **Logic constraints:** `AddBoolOr({l1, l2.Not()})`; `AddBoolAnd({...})`; `AddImplication(a, b)`; `AddExactlyOne({...})` (literals must be `BoolVar`); `AddEquality(x, 5).OnlyEnforceIf(b)` or `.OnlyEnforceIf({b, c.Not()})` (one-way `b ⇒ constraint`; `b` false leaves it free; works on any constraint)
- **Arithmetic constraints:** `AddEquality`, `AddNotEqual`, `AddLessOrEqual`, `AddLessThan`, `AddGreaterOrEqual`, `AddGreaterThan` `(expr, expr)`; `AddLinearConstraint(expr, Domain(lo, hi))`; `AddMultiplicationEquality(t, {a, b})`; `AddModuloEquality(t, a, m)`; `AddAbsEquality(t, e)`; `AddMinEquality(t, vars)`; `AddMaxEquality(t, vars)`
- **Other constraints:**
  - counting: `AddAllDifferent(vars)`
  - indexing/extensional: `AddElement(idx, std::vector<int64_t>{...}, target)` (target = values[idx], 0-based); `AddElement(idx, std::vector<LinearExpr>{...}, target)`; `AddVariableElement(idx, vars, target)`; `TableConstraint t = AddAllowedAssignments(vars); t.AddTuple({0, 1});`; `AutomatonConstraint au = AddAutomaton(vars, start, std::vector<int>{finals}); au.AddTransition(from, to, label);`
  - graph: `CircuitConstraint c = AddCircuitConstraint(); c.AddArc(tail, head, lit);` (nodes 0..n-1, one literal per allowed arc; a self-loop arc `(i, i, lit)` means node i is skipped)
  - scheduling: `NewIntervalVar(start, size, end)`; `NewFixedSizeIntervalVar(start, size)`; `NewOptionalIntervalVar(start, size, end, present)`; `AddNoOverlap(intervals)`; `CumulativeConstraint cu = AddCumulative(cap); cu.AddDemand(iv, d);`; `NoOverlap2DConstraint o = AddNoOverlap2D(); o.AddRectangle(x_iv, y_iv);`
- **Objectives and solving:** `model.Minimize(expr)` / `model.Maximize(expr)` (integer expression); `Solve(model.Build())` returns a `CpSolverResponse`: `r.status()` (`CpSolverStatus::OPTIMAL`, `FEASIBLE`, `INFEASIBLE`), `r.objective_value()`, `SolutionIntegerValue(r, x)`, `SolutionBooleanValue(r, b)`; link `ortools::ortools` (CMake `find_package(ortools CONFIG)`)

## Efficient modelling
First write a correct model. Then make it fast for OR-Tools CP-SAT:
- **Native globals:** `AddAllDifferent`, `AddCircuitConstraint`, `AddNoOverlap`, `AddCumulative`, `AddElement`, `AddAllowedAssignments` are each one CP-SAT constraint; not pairwise `OnlyEnforceIf` rules.
- **Linear 0/1:** one-of-n choices as `AddExactlyOne(bools)` and costs as `LinearExpr::WeightedSum(x, w)` feed CP-SAT's LP relaxation; `AddMultiplicationEquality` and `AddAbsEquality` are not linear: avoid where a linear form exists.
- **Tight domains:** the tightest valid `Domain(lo, hi)` on each `NewIntVar`, also a variable holding the objective; `Domain::FromValues({...})` for sparse values.
- **Optional parts:** `NewOptionalIntervalVar(start, size, end, present)` is switched off by one literal.
- **Symmetry:** interchangeable items `AddLessOrEqual(q[i], q[i + 1])`.
- **Implied constraints:** redundant totals: `AddEquality(LinearExpr::Sum(bs), k)` Σ capacity ≥ Σ demand.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://developers.google.com/optimization/cp
