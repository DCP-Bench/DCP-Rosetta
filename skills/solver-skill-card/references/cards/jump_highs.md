# JuMP (Julia, HiGHS) — Julia, mixed-integer linear programming (linear constraints only)

## Minimal working example (knapsack)
```julia
using JuMP, HiGHS
values, weights, capacity = [6, 10, 12], [1, 2, 3], 5
model = Model(HiGHS.Optimizer)
set_silent(model)
@variable(model, x[1:3], Bin)
@constraint(model, sum(weights[i] * x[i] for i in 1:3) <= capacity)
@objective(model, Max, sum(values[i] * x[i] for i in 1:3))
optimize!(model)
println(round(Int, objective_value(model)), " ", round.(Int, value.(x)))
```

## API
- **Decision variables:** `@variable(model, 0 <= v[1:n, 1:m] <= 9, Int)` (`Bin` binary; omit `Int` for continuous; `@variable(model, b, Bin)` or `@variable(model, b, binary = true)` for a scalar; indices are 1-based; `v[i, :]` slices); give every integer variable finite bounds
- **Logic constraints:** `@constraint(model, b => {e <= k})` (b ⇒ e ≤ k); `@constraint(model, !b => {e >= k})`; plain linear forms over binaries (`a + b <= 1`)
- **Arithmetic constraints:** `@constraint(model, e <= k)` with `<=`, `>=`, `==` only (`<`, `>`, `!=` raise errors: use `<= k - 1`); `@constraint(model, lo <= e <= hi)`; families `@constraint(model, [i = 1:n, j = 1:m], e[i, j] <= 1)`; `sum(v[i] for i in 1:n if cond)`; `@expression(model, ex, e)`; `fix(v, 3; force = true)`; no `abs`, `min`, `max`, `x * y` or `x^2` of variables
- **Other constraints:**
  - extensional: `@constraint(model, [v[1], v[2]] in MOI.Table(rows))` (`rows` a `Float64` matrix, one allowed tuple per row; variables integer with finite bounds)
  - ordering: `@constraint(model, v in MOI.AllDifferent(n))` (v a vector of n integer variables with finite bounds); `@constraint(model, [x, y] in MOI.SOS1([1.0, 2.0]))` (at most one nonzero)
- **Objectives and solving:** `@objective(model, Min, e)` or `Max` (linear; omit for feasibility); `optimize!(model)`; `termination_status(model)` (`OPTIMAL`), `is_solved_and_feasible(model)`; `value(v)` and `value.(v)` return `Float64`: `round(Int, ...)` them; `objective_value(model)`; `set_time_limit_sec(model, 30)`; `set_attribute(model, "mip_rel_gap", 0.0)`

## Efficient modelling
Once the model is correct, these often help HiGHS (LP-based branch and cut):
- **Tight bounds:** tight finite bounds in `@variable(model, lo <= v <= hi, Int)`; they set every big-M, and a smaller M gives a stronger LP.
- **One-hot:** `Bin` `y[i, v]`, `sum(y[i, :]) == 1`, `x[i] == sum(v * y[i, v] for v in vals)`; all-different `sum(y[:, v]) <= 1`. `MOI.AllDifferent` and `MOI.Table` are not native: bridged to binaries.
- **Linear forms:** `z <= a`, `z <= b`, `z >= a + b - 1` (AND); minimised `m >= x` per `x` (max); minimised `d >= a - b`, `d >= b - a` (abs): plain LP rows.
- **Big-M:** `s1 + p1 <= s2 + M * (1 - b)`, tighter with a small valid `M`; `b => {e <= k}` is bridged to such a row from variable bounds.
- **Size:** `Bin` variables for just the pairs or values that can occur keep the MIP small.
- **Symmetry:** `x[i] <= x[i + 1]` for interchangeable objects.
- **Implied rows:** `sum(cap) >= total_demand` tightens the relaxation.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://jump.dev/JuMP.jl/stable/
