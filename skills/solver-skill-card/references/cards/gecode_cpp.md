# Gecode (C++) — C++, constraint propagation with branching search

## Minimal working example (knapsack)
```cpp
#include <gecode/int.hh>
#include <gecode/minimodel.hh>
#include <gecode/search.hh>
#include <iostream>
using namespace Gecode;
class Knapsack : public IntMaximizeSpace {
public:
  BoolVarArray x;
  IntVar total;
  Knapsack() : x(*this, 3, 0, 1), total(*this, 0, 28) {
    IntArgs values({6, 10, 12}), weights({1, 2, 3}); int capacity = 5;
    linear(*this, weights, x, IRT_LQ, capacity);
    linear(*this, values, x, IRT_EQ, total);
    branch(*this, x, BOOL_VAR_NONE(), BOOL_VAL_MAX());
  }
  Knapsack(Knapsack& s) : IntMaximizeSpace(s) {
    x.update(*this, s.x);
    total.update(*this, s.total);
  }
  Space* copy() override { return new Knapsack(*this); }
  IntVar cost() const override { return total; }
};
int main() {
  BAB<Knapsack> e(new Knapsack);
  Knapsack* best = nullptr;
  while (Knapsack* s = e.next()) { delete best; best = s; }
  std::cout << best->total << " " << best->x << std::endl;
}
```

## API
- **Decision variables:** `IntVar(*this, lb, ub)`; `BoolVar(*this, 0, 1)`; `IntVarArray(*this, n, lb, ub)`; `BoolVarArray(*this, n, 0, 1)` (class members, each `update`d in the copy constructor; `IntVarArgs` has no `update`, so build it locally; matrix: flat `xs[i*m+j]`; `BoolVar` is not an `IntVar`: collect them in `BoolVarArgs`, which `linear` also accepts, or link one to a 0/1 `IntVar` with `channel(*this, b, x)`; `IntSet s(va)` from a named `IntArgs va`, since `IntSet s(IntArgs(v))` declares a function); `branch(*this, xs, INT_VAR_SIZE_MIN(), INT_VAL_MIN())` (every decision array needs a branching)
- **Logic constraints:** `rel(*this, e)` with `&&`, `||`, `!`, `>>` (implication) over Boolean expressions, e.g. `rel(*this, (x == 1) >> (y != 2))`; `BoolVar b = expr(*this, x <= y)` (reification; `expr` of a bare `BoolVar` is ambiguous: use it directly); `clause(*this, BOT_OR, pos, neg, 1)`
- **Arithmetic constraints:** `rel(*this, e1 == e2)` with `==`, `!=`, `<`, `<=`, `>`, `>=` over `+ - * / %`, `abs()`, `min()`, `max()`, `sum()`; `mult(*this, x, y, z)` (z = x·y; there is no `times`); `linear(*this, xs, IRT_EQ, k)` (unweighted sum); `linear(*this, IntArgs(c), xs, IRT_LQ, k)` (weighted sum; use `IntArgs(std::vector<int>(n, 1))` for filled vectors, not `IntArgs(n, 1)`; `IRT_EQ`, `IRT_NQ`, `IRT_LE`, `IRT_GQ`, `IRT_GR`)
- **Other constraints:**
  - counting: `distinct(*this, xs)`; `count(*this, xs, v, IRT_EQ, c)`
  - indexing/extensional: `element(*this, IntArgs(arr), idx, res)` (res = arr[idx], 0-based); `TupleSet ts(arity); ts.add(IntArgs({...})); ts.finalize(); extensional(*this, xs, ts)` (a `TupleSet` made without `arity` throws on `add`)
  - ordering: `rel(*this, xs, IRT_LQ)` (non-decreasing); `lex(*this, xs, IRT_LQ, ys)`
  - graph: `circuit(*this, succ)`
  - scheduling: `cumulative(*this, cap, starts, IntArgs(dur), IntArgs(use))`; `unary(*this, starts, IntArgs(dur))` (each start a distinct variable)
- **Objectives and solving:** derive from `IntMaximizeSpace` / `IntMinimizeSpace` with `IntVar cost() const override`; `BAB<M> e(new M)` (last `e.next()` is optimal); satisfaction: derive from `Space`, `DFS<M> e(new M); M* s = e.next();`; values: `s->x.val()`, `std::cout << s->xs`; link `-lgecodesearch -lgecodeminimodel -lgecodeint -lgecodekernel -lgecodesupport`

## Efficient modelling
Once the model is correct, these often help Gecode:
- **Native globals:** `distinct`, `circuit`, `element`, `extensional`, `cumulative`, `unary` are Gecode global constraints, usually stronger than pairwise `expr`/`rel` with `||`.
- **Propagation level:** `distinct(*this, xs, IPL_DOM)` prunes more than the default `IPL_VAL`; `IPL_BND` on `linear` requests bounds propagation only.
- **Linear sums:** one `linear(*this, w, xs, IRT_LQ, k)` states the whole weighted sum over an array.
- **Tight domains:** tight `IntVar(*this, lb, ub)` or `IntSet` with holes.
- **Symmetry:** for items identical in data and role: `rel(*this, xs, IRT_LQ)`; `lex(*this, a, IRT_LQ, b)`.
- **Implied constraints:** totals Gecode cannot infer: `linear(*this, xs, IRT_EQ, k)` over a partition.
- **Search:** one `branch` per array, in the order to decide them (often decisions first, objective last); `INT_VAR_SIZE_MIN()` picks the smallest domain.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://www.gecode.org/doc-latest/reference/
