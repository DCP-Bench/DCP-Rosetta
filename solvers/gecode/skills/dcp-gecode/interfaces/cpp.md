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
  Knapsack(const IntArgs& values, const IntArgs& weights, int capacity)
      : x(*this, values.size(), 0, 1), total(*this, 0, Int::Limits::max) {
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
  BAB<Knapsack> e(new Knapsack(IntArgs({6, 10, 12}), IntArgs({1, 2, 3}), 5));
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
  - graph: `circuit(*this, succ)` (all nodes are on the circuit; Gecode has no `subcircuit`)
  - scheduling: `cumulative(*this, cap, starts, IntArgs(dur), IntArgs(use))`; `unary(*this, starts, IntArgs(dur))` (each start a distinct variable); optional tasks, `BoolVarArgs pres` true when the task runs: `unary(*this, starts, IntArgs(dur), pres)`, `cumulative(*this, cap, starts, IntArgs(dur), IntArgs(use), pres)`
- **Objectives and solving:** derive from `IntMaximizeSpace` / `IntMinimizeSpace` with `IntVar cost() const override`; `BAB<M> e(new M)` (last `e.next()` is optimal); satisfaction: derive from `Space`, `DFS<M> e(new M); M* s = e.next();`; values: `s->x.val()`, `std::cout << s->xs`; link `-lgecodesearch -lgecodeminimodel -lgecodeint -lgecodekernel -lgecodesupport`
- **Integer limit:** `IntVar` values are `int` (±2147483646); a `long long` constant beyond that is narrowed silently (`rel(*this, a >= 3000000000LL)` came out vacuous; `IntVar(*this, 0, 3000000000LL)` threw "empty domain"), so keep constants and sums in range.

## Efficient modelling
Once the model is correct, these often help Gecode:
- **Native globals:** `distinct`, `circuit`, `element`, `extensional`, `cumulative`, `unary` are Gecode global constraints, usually stronger than pairwise `expr`/`rel` with `||`.
- **Propagation level:** `distinct(*this, xs, IPL_DOM)` prunes more than the default `IPL_VAL`; `IPL_BND` on `linear` requests bounds propagation only.
- **Linear sums:** one `linear(*this, w, xs, IRT_LQ, k)` states the whole weighted sum over an array.
- **Tight domains:** tight `IntVar(*this, lb, ub)` or `IntSet` with holes.
- **Symmetry:** for items identical in data and role: `rel(*this, xs, IRT_LQ)`; `lex(*this, a, IRT_LQ, b)`.
- **Implied constraints:** totals Gecode cannot infer: `linear(*this, xs, IRT_EQ, k)` over a partition.
- **Search:** one `branch` per array, in the order to decide them (often decisions first, objective last); `INT_VAR_SIZE_MIN()` picks the smallest domain.

Docs: https://www.gecode.org/doc-latest/reference/
