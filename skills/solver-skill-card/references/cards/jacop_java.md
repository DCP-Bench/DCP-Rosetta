# JaCoP (Java) — Java, finite-domain constraint propagation with depth-first search

## Minimal working example (knapsack)
```java
import org.jacop.constraints.LinearInt;
import org.jacop.core.IntVar;
import org.jacop.core.Store;
import org.jacop.search.*;
import java.util.Arrays;
public class Knapsack {
  public static void main(String[] args) {
    Store store = new Store();
    int[] values = {6, 10, 12}, weights = {1, 2, 3}; int capacity = 5;
    IntVar[] x = new IntVar[3];
    for (int i = 0; i < 3; i++) x[i] = new IntVar(store, "x" + i, 0, 1);
    IntVar total = new IntVar(store, "total", 0, 28), cost = new IntVar(store, "cost", -28, 0);
    store.impose(new LinearInt(x, weights, "<=", capacity));
    store.impose(new LinearInt(x, values, "==", total));
    store.impose(new LinearInt(new IntVar[]{total, cost}, new int[]{1, 1}, "==", 0));
    DepthFirstSearch<IntVar> search = new DepthFirstSearch<>();
    search.setPrintInfo(false);
    SimpleSelect<IntVar> select = new SimpleSelect<>(x, new SmallestDomain<>(), new IndomainMax<>());
    search.labeling(store, select, cost);
    System.out.println(total.value() + " " + Arrays.stream(x).map(IntVar::value).toList());
  }
}
```

## API
- **Decision variables:** `new IntVar(store, "name", lb, ub)`; `new BooleanVar(store, "name")` (is an `IntVar`, 0/1); set of values: `v = new IntVar(store, "v", 1, 1); v.addDom(4, 4)`; read `v.value()` after a solution; `store.impose(c)` posts a constraint
- **Logic constraints:** `Reified(c, b)` (b ⇔ c); `Implies(b, c)` (b ⇒ c, b a 0/1 var); `Or(c1, c2)`, `And(c1, c2)`, `Not(c)`, `IfThen(c, t)`, `IfThenElse(c, t, e)` over primitive constraints such as `XeqC(x, 1)`, `XneqC`, `XgteqC`, `XlteqC`, `XeqY`, `XneqY`, `XltY`, `XlteqY`, `XgteqY`
- **Arithmetic constraints:** `XplusYeqZ(x, y, z)`, `XplusCeqZ(x, c, z)`, `XplusYeqC(x, y, c)`, `XmulYeqZ(x, y, z)`, `XmulCeqZ(x, c, z)`, `AbsXeqY(x, y)`, `Max(vars, m)`, `Min(vars, m)`; `LinearInt(vars, int[] coeffs, "==", rhs)` (`"<="`, `">="`, `"<"`, `">"`, `"!="`; rhs an int or an `IntVar`); `SumInt(vars, "==", total)`
- **Other constraints:**
  - counting: `Alldifferent(vars)`; `Alldistinct(vars)` (stronger propagation); `Count(vars, cnt, value)` (cnt = #vars equal to value); `GCC(vars, occ)` (`occ[i]` counts value `lb+i`)
  - indexing/extensional: `Element(idx, int[] arr, res)` (res = arr[idx], idx is 1-based; also `IntVar[]` arrays; `Element(idx, arr, res, -1)` makes idx 0-based); `Table(vars, int[][] tuples)`; `Regular(fsm, vars)` with `FSM`, `FSMState`, `FSMTransition(new IntervalDomain(lo, hi), nextState)` (`f.allStates`, `f.initState`, `f.finalStates`)
  - graph: `Circuit(succ)` (successors 1-based); `Subcircuit(succ)`
  - scheduling: `Cumulative(starts, durations, usages, limit)` (all `IntVar[]`, `limit` an `IntVar`); `Diff2(new IntVar[][]{{x, y, dx, dy}, ...})` (non-overlapping rectangles)
- **Objectives and solving:** `DepthFirstSearch<IntVar> search`; `search.labeling(store, new SimpleSelect<>(vars, varOrder, valOrder))` for satisfaction, `search.labeling(store, select, cost)` minimises the `IntVar cost` (maximise by minimising its negation); returns whether a solution was found, values are then readable; `search.setPrintInfo(false)`, `search.setTimeOut(seconds)`; var orders `SmallestDomain<>()`, `MostConstrainedStatic<>()`, `LargestDomain<>()`, `SmallestMin<>()`; value orders `IndomainMin<>()`, `IndomainMax<>()`, `IndomainMiddle<>()`, `IndomainRandom<>()`; `new InputOrderSelect<>(store, vars, new IndomainMin<>())` (input order)

## Efficient modelling
Once the model is correct, these often help JaCoP:
- **Native globals:** `Circuit(succ)`, `Cumulative`, `Diff2`, `Table`, `Count`/`GCC` are dedicated classes, usually stronger than pairwise `Or`, `Reified` or `XmulYeqZ`.
- **Linear:** exactly-one over 0/1 variables and weighted totals as `LinearInt(vars, coeffs, "==", rhs)`, one constraint; each `XmulYeqZ` needs an auxiliary result variable. A `SumInt(parts, "==", total)` next to individual sums adds an implied total.
- **Lookups:** `Element(idx, int[] row, res)` per row, also for a small-domain factor.
- **Tight domains:** tight `new IntVar(store, "x", lb, ub)`, also for the objective.
- **All-different:** `Alldistinct(vars)` is domain-consistent.
- **Symmetry:** `XlteqY(a[i], a[i + 1])` for interchangeable variables; `LexOrder(rowA, rowB)` for identical rows.
- **Search:** `SimpleSelect<>(decisionVars, new SmallestDomain<>(), new IndomainMin<>())` over the deciding variables.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://github.com/radsz/jacop
