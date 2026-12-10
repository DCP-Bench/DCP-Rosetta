# HiGHS (C++) — C++, linear and mixed-integer linear programming (branch and cut)

## Minimal working example (knapsack)
```cpp
#include <cmath>
#include <iostream>
#include <vector>
#include "Highs.h"
void knapsack(Highs& h, const std::vector<double>& values, std::vector<double> weights, double capacity) {
  HighsInt n = values.size();
  std::vector<HighsInt> idx;
  for (HighsInt i = 0; i < n; i++) {
    h.addVar(0, 1);
    h.changeColIntegrality(i, HighsVarType::kInteger);
    h.changeColCost(i, values[i]);
    idx.push_back(i);
  }
  h.changeObjectiveSense(ObjSense::kMaximize);
  h.addRow(-kHighsInf, capacity, n, idx.data(), weights.data());
}
int main() {
  Highs h;
  h.setOptionValue("output_flag", false);
  knapsack(h, {6, 10, 12}, {1, 2, 3}, 5);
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
Once the model is correct, these often help HiGHS (LP-based branch and cut):
- **Tight bounds:** tight `h.addVar(lb, ub)`; a big-M as small as valid (`emax - k`, a horizon), since a large M makes the LP relaxation weak.
- **One-hot encoding:** few values: `y[i][v]` with `Σ_v y[i][v] = 1`, and all-different as `Σ_i y[i][v] <= 1`; these rows are tight in the LP, unlike big-M disjunctions.
- **Linearisations:** when `m` and `d` are minimised, `m = max(xs)` as `m - x >= 0` and `d = |a - b|` as `d >= a - b`, `d >= b - a` need only continuous columns, no extra binaries.
- **Linear objective:** costs by `changeColCost` (table cost `Σ c[i][v]·y[i][v]`) form the LP objective, so the relaxation bound reflects them.
- **Symmetry:** for interchangeable objects, `x[i] - x[i+1] <= 0` rows forbid permuted copies of a solution.
- **Implied rows:** `Σ capacity >= Σ demand`; columns for just the values that can occur keep the LP small.

Docs: https://ergo-code.github.io/HiGHS/stable/interfaces/cpp/
