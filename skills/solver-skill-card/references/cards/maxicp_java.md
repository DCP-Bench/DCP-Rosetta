# MaxiCP (Java) — Java, constraint programming with propagation and depth-first search

## Minimal working example (knapsack)
```java
import org.maxicp.cp.engine.core.*;
import org.maxicp.search.*;
import static org.maxicp.cp.CPFactory.*;
public class Knapsack {
    static CPIntVar knapsack(CPSolver cp, CPBoolVar[] x, int[] values, int[] weights, int capacity) {
        CPIntVar[] w = new CPIntVar[x.length], v = new CPIntVar[x.length];
        for (int i = 0; i < x.length; i++) { w[i] = mul(x[i], weights[i]); v[i] = mul(x[i], values[i]); }
        cp.post(le(sum(w), capacity));
        return sum(v);
    }
    public static void main(String[] args) {
        CPSolver cp = makeSolver();
        CPBoolVar[] x = makeBoolVarArray(cp, 3);
        CPIntVar total = knapsack(cp, x, new int[]{6, 10, 12}, new int[]{1, 2, 3}, 5);
        DFSearch search = makeDfs(cp, Searches.firstFailBinary(x));
        search.onSolution(() -> System.out.println(total.min() + " " + java.util.Arrays.toString(x)));
        search.optimize(cp.maximize(total));
    }
}
```

## API
- **Decision variables:** `makeIntVar(cp, lb, ub)`; `makeBoolVar(cp)`; `makeIntVarArray(cp, n, lb, ub)`; `makeBoolVarArray(cp, n)` (`CPBoolVar` is a `CPIntVar`)
- **Logic constraints:** `cp.post(or(bs))`; `not(b)`; `cp.post(implies(a, b))`; `isEq(x, v)`, `isLe(x, y)`, `isLt(x, c)`, `isOr(bs)` → `CPBoolVar` (reification)
- **Arithmetic constraints:** `cp.post(eq(x, y))` (also `neq`, `le`, `lt`, `ge`, `gt`; `y` a variable or `int`); `sum(xs)`; `mul(x, c)`; `mul(x, y)`; `plus(x, c)`, `minus(x, c)` (`int c` only; x + y: `sum(x, y)`); `minus(x)`; `max(xs)`; `minimum(xs)`
- **Other constraints:**
  - counting: `cp.post(allDifferent(xs))`
  - indexing/extensional: `element(arr, idx)` → `CPIntVar` (0-based; `arr` is `int[]` or `CPIntVar[]`); `cp.post(table(xs, rows))`
  - graph: `cp.post(circuit(succ))` (all nodes are on the circuit; MaxiCP 0.0.3 has no `subcircuit`)
  - scheduling: `makeIntervalVar(cp, false, d)`; `start(iv)`; `end(iv)`; `cp.post(endBeforeStart(a, b))`; `cp.post(noOverlap(ivs))`; `makespan(ivs)`; optional task: `makeIntervalVar(cp, true, d)`, its presence is the `CPBoolVar` `iv.status()` (`cp.post(eq(iv.status(), b))`), and `noOverlap` and `pulse` skip absent ones; one of several machines: `cp.post(alternative(task, alts))` with `alts` optional intervals; `cp.post(le(sum(pulse(iv, h), ...), cap))` (cumulative)
- **Objectives and solving:** `DFSearch s = makeDfs(cp, Searches.firstFailBinary(xs))`; `s.onSolution(() -> ...)` (read `x.min()` there; the last call is the optimum); `s.optimize(cp.minimize(obj))` or `cp.maximize(obj)`; satisfaction: `s.solve(st -> st.numberOfSolutions() >= 1)`
- **Integer limit:** values are `int`; a `mul`/`sum` whose bounds would pass `Integer.MAX_VALUE` throws `IntOverFlowException`: keep sums and products within ±2147483646.

## Efficient modelling
Once the model is correct, these often help MaxiCP:
- **Native globals:** `allDifferent(xs)`, `circuit(succ)`, `table(xs, rows)`, `noOverlap(ivs)`, `among(xs, Set.of(v), nVar)` are dedicated globals; pairwise `isEq`/`or` reified bools add a var + constraint per pair.
- **Strength:** `allDifferentDC(xs)` prunes to domain consistency where `allDifferent(xs)` only forward-checks; costlier per call.
- **Linear terms:** `mul(b, c)` (`CPBoolVar b`, `int c`) is a scaled view, no constraint; `sum(xs, k)` is one linear `Sum`; `mul(x, y)` of two variables posts a product constraint.
- **Tight domains:** tight bounds in `makeIntVar(cp, lb, ub)` or `makeIntVar(cp, Set.of(...))`; `element(row, idx)` narrows `idx` to valid indices.
- **Symmetry:** for items identical in data and role: `cp.post(le(x[i], x[i + 1]))`.
- **Implied constraints:** totals the solver cannot infer: `sum(bools, k)` over a partition, Σ capacity ≥ Σ demand.

Docs: http://www.maxicp.org
