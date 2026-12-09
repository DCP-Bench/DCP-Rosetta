# IDP-Z3 (FO(.)) — FO(.), first-order model expansion over finite domains (Z3-backed)

## Minimal working example (knapsack)
```idp
vocabulary V {
    type I <: Int
    values, weights: I -> Int
    capacity: () -> Int
    x: I -> Bool
    maximize: () -> Int
}
theory T:V {
    sum{{ weights(i) | i in I: x(i) }} =< capacity().
    maximize() = sum{{ values(i) | i in I: x(i) }}.
}
structure S:V {
    I := {0..2}. values := {0 -> 6, 1 -> 10, 2 -> 12}. weights := {0 -> 1, 1 -> 2, 2 -> 3}. capacity := 5.
}
procedure main() {
    print(maximize(T, S, term="maximize()"))
}
```

## API
- **Decision variables:** in `vocabulary`: `type I <: Int`; `c: () -> Int`; `f: I -> Int`; `g: I * J -> Int`; `p: I -> Bool`; `partial f: I -> Int` (guard every use); integer-valued symbols need bounds in the theory; every declared type needs an interpretation (e.g. `T := {0..4}.` in a structure)
- **Logic constraints:** `&`, `|`, `~`, `=>`, `<=>`; `!i in I: phi.`; `!i, j in I: phi.`; `?i in I: phi.`; `if c then a else b`
- **Arithmetic constraints:** `=`, `~=`, `<`, `=<`, `>`, `>=`; `+ - * / %`; `abs(e)`; `sum{{ t | i in I: phi }}` (a product term needs parentheses: `sum{{ (w(i) * f(i)) | i in I: p(i) }}`)
- **Other constraints:**
  - counting: `#{ i in I: phi }`
  - indexing/extensional: `f(e)` with a variable index; tables as interpretations in `structure`: `r := {(0, 2), (1, 0)}.`, `f := {0 -> 6, 1 -> 10}.`
- **Objectives and solving:** `maximize: () -> Int` (any name) with `maximize() = e.` in the theory; `print(maximize(T, S, term="maximize()"))` or `minimize(...)` in `procedure main()`; satisfaction: `model_check(T, S)` (sat/unsat), `pretty_print(model_expand(T, S, max=1))` (prints e.g. `x := {0, 1}.` or `f := {0 -> 4}.`)

## Efficient modelling
Once the model is correct, these often help IDP-Z3 (grounds FO(.) over finite types into Z3):
- **Typed domains:** `type Val <: Int`, `x: Pos -> Val` with `Val := {0..9}.` gives each symbol a finite range, not an open `Int`.
- **Counting:** `!t in T: #{ k in K: assign(t, k) } = 1.` is one sum per `t`; an inverse `!p in Pos: y(x(p)) = p.` can replace pairwise `~=`.
- **Grounding size:** each quantifier multiplies instances by its type size, so 3+ nested variables grow fast; `!i in I: x(i) < m() => ?j in I: x(j) = x(i) + 1 & adj(i, j).` nests two.
- **Lookups:** `a(p) = x((p + 1) % n())` is one application; filtering `j = f(i)` over `i, j` grounds every pair.
- **Products:** `!t in T, k in K: l(t) = k => c(t) = k * p(t).` leaves linear terms when `K` is small.
- **Symmetry:** `!i, j in Pos: j = i + 1 => x(i) =< x(j).` for interchangeable items.
- **Implied:** a redundant total `#{ p in Pos: x(p) > 1 } = 2.` adds a constraint implied by the rest.
The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

Docs: https://docs.idp-z3.be/
