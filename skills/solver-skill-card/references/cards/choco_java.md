# Choco (Java) — Java, constraint propagation with branching search

## Minimal working example (knapsack)
```java
import org.chocosolver.solver.Model;
import org.chocosolver.solver.Solution;
import org.chocosolver.solver.variables.BoolVar;
import org.chocosolver.solver.variables.IntVar;
import java.util.Arrays;
public class Knapsack {
  public static void main(String[] args) {
    int[] values = {6, 10, 12}, weights = {1, 2, 3};
    int capacity = 5;
    Model model = new Model("knapsack");
    BoolVar[] x = model.boolVarArray("x", 3);
    IntVar total = model.intVar("total", 0, 28);
    model.scalar(x, weights, "<=", capacity).post();
    model.scalar(x, values, "=", total).post();
    Solution best = model.getSolver().findOptimalSolution(total, Model.MAXIMIZE);
    System.out.println(best.getIntVal(total) + " " + Arrays.toString(Arrays.stream(x).mapToInt(best::getIntVal).toArray()));
  }
}
```

## API
- **Decision variables:** `model.intVar("x", lb, ub)`; `model.intVar("y", new int[]{1, 4, 7})` (set of values); `model.intVar(c)` (constant); `model.boolVar("b")`; `model.intVarArray("xs", n, lb, ub)`; `model.boolVarArray("bs", n)`; `model.intVarMatrix("m", r, c, lb, ub)`; `model.boolVarMatrix("bm", r, c)`; `BoolVar` is an `IntVar` (0/1)
- **Logic constraints:** every constraint must end with `.post()`; `c.reify()` returns a `BoolVar` equivalent to `c`; `c.reifyWith(b)` (`b` ⇔ `c`); `model.ifThen(b, c)` / `model.ifThen(c1, c2)` (⇒); `model.ifThenElse(b, c1, c2)`; `model.or(c1, c2)`, `model.and(c1, c2)`, `model.not(c)`; `model.reifyXeqY(x, y, b)`; `model.addClauses(posBools, negBools)` (one clause)
- **Arithmetic constraints:** `model.arithm(x, "<=", y)` (also `"="`, `"!="`, `"<"`, `">"`, `">="`; `y` may be an `int`); `model.arithm(x, "+", y, "=", z)` (also `"-"`; `z` may be an `int`); `model.sum(xs, "<=", k)` (`k` int or `IntVar`; also `BoolVar[]`); `model.scalar(xs, coeffs, "=", total)` (`int[]` coefficients); `model.times(x, y, z)`; `model.absolute(y, x)` (y = |x|); `model.max(m, xs)`, `model.min(m, xs)`; `model.member(x, new int[]{..})`; expressions: `x.add(y).mul(2).le(z).post()` (`add sub mul div mod abs`; `eq ne lt le gt ge`)
- **Other constraints:**
  - counting: `model.allDifferent(xs)`; `model.allDifferent(xs, "AC")`; `model.count(v, xs, n)` (`v` int or `IntVar`); `model.globalCardinality(xs, values, occurrences, closed)`; `model.nValues(xs, n)`
  - indexing/extensional: `model.element(res, int[] row, idx, 0)` (res = row[idx - offset]; also `IntVar[]`); `Tuples t = new Tuples(true); t.add(1, 2); model.table(new IntVar[]{x, y}, t)` (`true` = allowed, `false` = forbidden); `model.regular(xs, new FiniteAutomaton("(0|1)*2"))` (symbols are digits 0-9)
  - ordering: `model.increasing(xs, 0)` (non-strict, distance 0); `model.lexLessEq(xs, ys)`; `model.inverseChanneling(xs, ys, 0, 0)` (index offsets)
  - graph: `model.circuit(succ)` (0-based); `model.subCircuit(succ, 0, size)`
  - scheduling: `model.cumulative(starts, int[] durations, int[] heights, int capacity)`; `model.diffN(xs, ys, widths, heights, true)`; `model.binPacking(binOf, int[] sizes, loads, 0)`
- **Objectives and solving:** `Solution s = model.getSolver().findOptimalSolution(obj, Model.MAXIMIZE)` (or `Model.MINIMIZE`; `null` if infeasible); satisfaction: `Solution s = model.getSolver().findSolution()`; `s.getIntVal(v)`; `model.getSolver().solve()` then `v.getValue()`; `model.getSolver().limitTime("10s")`

## Efficient modelling
First write a correct model. Then make it fast for Choco:
- **Native globals:** `model.allDifferent(xs)`, `model.circuit(succ)`, `model.element`, `model.table`, `model.cumulative` are native globals; avoid pairwise `arithm` or `reify()` decompositions.
- **Stronger filtering:** `model.allDifferent(xs, "AC")`: domain-consistent filtering.
- **Linear sums:** `model.scalar(bools, coeffs, "<=", cap)`, `model.sum(xs, "=", total)` are native linear constraints; use `model.times(x, y, z)` only for true products.
- **Tight domains:** tightest bounds in `model.intVar(lb, ub)`; `new int[]{1, 4, 7}` for allowed values.
- **Symmetry:** interchangeable items `model.increasing(xs, 0)`; identical rows `model.lexLessEq(a, b)`.
- **Implied constraints:** add a redundant `model.sum(bs, "=", k)`.
- **Search:** `Search.lastConflict(Search.domOverWDegSearch(xs))` favours failing variables; `Search.inputOrderLBSearch(decisions)` decides key variables first.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://choco-solver.org/docs/
