# HiGHS (C++) — C++, linear and mixed-integer linear programming (branch and cut)

## Minimal working example (knapsack)
```cpp
#include <cmath>
#include <iostream>
#include <vector>
#include "Highs.h"
int main() {
  std::vector<double> values = {6, 10, 12}, weights = {1, 2, 3};
  double capacity = 5;
  Highs h;
  h.setOptionValue("output_flag", false);
  for (int i = 0; i < 3; i++) {
    h.addVar(0, 1);
    h.changeColIntegrality(i, HighsVarType::kInteger);
    h.changeColCost(i, values[i]);
  }
  h.changeObjectiveSense(ObjSense::kMaximize);
  std::vector<HighsInt> idx = {0, 1, 2};
  h.addRow(-kHighsInf, capacity, 3, idx.data(), weights.data());
  h.run();
  const std::vector<double>& x = h.getSolution().col_value;
  std::cout << std::llround(h.getInfo().objective_function_value) << " " << std::llround(x[0]) << std::llround(x[1]) << std::llround(x[2]) << std::endl;
}
```

## API
- **Decision variables:** `h.addVar(lb, ub)` appends a continuous column (index = `h.getNumCol()` before the call; `-kHighsInf`/`kHighsInf` for no bound); `h.changeColIntegrality(j, HighsVarType::kInteger)` makes it integer (binary = integer in [0,1]); `h.addVars(n, lbs.data(), ubs.data())`; `h.changeColsIntegrality(n, idx.data(), types.data())`; `h.changeColBounds(j, lb, ub)`
- **Linear constraints:** `h.addRow(lo, hi, n, idx.data(), coef.data())` adds `lo <= Σ coef[k]·x[idx[k]] <= hi` (`idx` is `std::vector<HighsInt>`, `coef` `std::vector<double>`; `==` is `lo == hi`; `<=` is `lo = -kHighsInf`; no `<`, `>`, `!=`; no products, logic, indicator or global constraints: everything is linear rows over columns)
- **Objectives and solving:** `h.changeColCost(j, c)` (sets, not adds; default 0); `h.changeObjectiveOffset(k)`; `h.changeObjectiveSense(ObjSense::kMinimize)` (default) or `kMaximize`; `h.run()`; `h.getModelStatus()` compared with `HighsModelStatus::kOptimal` (also `kInfeasible`, `kTimeLimit`); `h.modelStatusToString(s)`; `h.getSolution().col_value` (`std::vector<double>`: `std::llround` it); `h.getInfo().objective_function_value` (includes the offset)
- **Options:** `h.setOptionValue("output_flag", false)`; `"time_limit"` (double), `"threads"` (int), `"mip_rel_gap"` (double), `"random_seed"` (int); wrong option names return `HighsStatus::kError`

## Efficient modelling
First write a correct model. Then make it fast for HiGHS (LP-based branch and cut):
- **Tight bounds:** the tightest `h.addVar(lb, ub)`; big-M as small as valid (`emax - k`, a horizon), since a large M makes the LP relaxation weak.
- **One-hot encoding:** few values: `y[i][v]` with `Σ_v y[i][v] = 1`, and all-different as `Σ_i y[i][v] <= 1`; these rows are tight in the LP, unlike big-M disjunctions.
- **Linearisations:** when `m` and `d` are minimised, `m = max(xs)` as `m - x >= 0` and `d = |a - b|` as `d >= a - b`, `d >= b - a` need only continuous columns, no extra binaries.
- **Linear objective:** costs by `changeColCost` (table cost `Σ c[i][v]·y[i][v]`) form the LP objective, so the relaxation bound reflects them.
- **Symmetry:** for interchangeable objects, `x[i] - x[i+1] <= 0` rows forbid permuted copies of a solution.
- **Implied rows:** `Σ capacity >= Σ demand`; create only columns that can occur, to keep the LP small.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://ergo-code.github.io/HiGHS/stable/interfaces/cpp/
