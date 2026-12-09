---
name: solver-skill-card
description: How to write a minimal, verified skill file (card) for a combinatorial solver or modelling library, read by an LLM before it writes models. Use when creating or revising a solver skill.
---

# Writing a solver skill card

A card gives a model what it cannot reliably guess about one solver: how a model is set up, the exact API names and argument semantics, and the real pitfalls. It contains general solver knowledge only. Harness or benchmark glue (entrypoints, input reading, output registration) belongs in the task prompt, never in the card.

Evidence (DCP-Bench, 9 unfamiliar solvers, Haiku, single shot): no card 9/180 accepted, example only 56, API list only 81, both ~86–92. The example carries setup and glue (Gecode copy constructor, MaxiCP helpers). The API list carries breadth and argument semantics (Exact `addConstraint` flags). Keep both. On well-known solvers (CPMpy, MiniZinc, SCIP) the card still helped by removing errors (no card 35/60, card 41). A held-out check on 21 more solvers (cards written without the 20 test problems, 420 cases) gave no card 159, card 235. An Efficient modelling section follows the API list: first a correct model, then a fast one for this solver. Its measured effect is small (advice beyond a correct card rarely held up on unseen problems once modellers could test their models; the exception was ASP grounding size), so it names concrete, verified constructs and what they become inside the engine.

## Template

````markdown
# <Solver> (<language>) — <language>, <paradigm in one phrase>

## Minimal working example (knapsack)
```<lang>
<complete runnable program>
```

## API
- **Decision variables:** ...
- **Logic constraints:** ...
- **Arithmetic constraints:** ...
- **Other constraints:**
  - counting: ...
  - indexing/extensional: ...
  - ordering: ...
  - graph: ...
  - scheduling: ...
- **Objectives and solving:** ...

## Efficient modelling
Once the model is correct, these often help <engine>:
- **<Lever>:** `<construct>` ... (what it becomes in the engine)
- ...

Docs: <official docs URL>
````

Leave out any item or family the solver does not have. Do not write "none".

## Minimal working example
- 0/1 knapsack with values `[6, 10, 12]`, weights `[1, 2, 3]` and capacity `5`, on one line. Maximise, then print the optimum (22) and the solution in a single print.
- Satisfaction-only solver (no objective): SEND+MORE=MONEY instead, with digits 0..9, all different, S and M non-zero and the sum as one linear equation; print the 8 digits `[9, 5, 6, 7, 1, 0, 8, 2]` (S E N D M O R Y) in a single print.
- Follow the official docs' recommended, modern style (for example CPMpy `model = cp.Model(); model.add(...)`). Check the getting-started or tutorial page; when the docs offer several APIs, pick the one the target users will need.
- Add constraints the way a long model would: create the model empty and add one statement per constraint.
- Build the model in a function (in C++ a constructor) that takes the data as arguments and returns the model and the variables to read, and solve and print after it: the build part carries over to any harness unchanged, and the data stay out of the model. In a modelling language (MiniZinc, Essence', ASP, IDP) the model file is the build part on its own, with the data as parameters or facts. A MiniZinc `output` item prints only the solution (MiniZinc does not print the objective beside an output item), so a MiniZinc example prints `{"x": [false, true, true]}` and ends with `OPTIMAL_SOLUTION`; Parasol prints `_objective = 22;` itself. A satisfaction-only example builds SEND+MORE=MONEY in a function without data arguments.
- Include the imports and setup. No comments, no blank lines that aren't needed, no file input, no unused code.
- Keep only what the solver itself requires, such as a mandatory copy constructor.

## API rows
- Write every name in `code`; prose and code must be visually distinct.
- One form per concept. Prefer the forms real models use most (count them in a corpus of accepted models when one exists). Omit rare functions; a modeller can guess them from the name or look them up.
- Don't repeat what the example already shows (imports, setup).
- Semantics only as short symbolic notes, e.g. `(h ⇔ Σ ≥ k)`, `(0-based)`, `(int c only)`.
- Pitfalls only when tested and real: a missing library load, an operator that silently does nothing, a crash, a misleading return value.
- No encoding recipes or modelling advice in API rows (how to linearise an implication, how to build alldifferent from Booleans, which global to use for which structure). Modelling advice goes in the Efficient modelling section.
- No solving or diagnosis tutorial: no statuses beyond what reading a result needs, no time-limit tuning, no UNSAT debugging.

## Efficient modelling section
- Heading `## Efficient modelling`, then `Once the model is correct, these often help <engine>:`, naming the engine (e.g. `OR-Tools CP-SAT`, `CBC (LP-based branch and cut)`, `Chuffed (lazy clause generation)`).
- 5-7 bullets. Each is a bold lever with the solver's own construct in `code`, and says what it becomes inside the engine (one propagator, a row the LP bound uses, clauses, ground rules) or which form it is usually stronger than. Vague hints are ignored; give the construct.
- Suggestions and common practice, not rules. A bullet says what a construct becomes or what it often beats (`usually stronger than pairwise …`, `keeps the encoding small`, `for items identical in data and role, …`). It never forbids or prescribes a modelling choice (no never, avoid, do not, only, must, instead of, keep … small): modellers follow such words even where the problem needs the other form, and a wrong ban costs more than a missed speed-up. Imperatives belong to verified API facts only, and those go in the API list.
- Levers, only those the solver has: native globals instead of decompositions; linear forms (MIP: one-hot, tight big-M, indicator rows); tight domains and bounds; lookups; symmetry; implied constraints; search (only when the model controls search); a family lever where relevant (ASP grounding size, SAT/PB encoding size, SMT theory choice).
- At most 1260 characters, heading included.
- Every idiom is complete and valid as written, a constraint posted the way the solver posts one (`m &= c`, `model += c`, `cp.post(c)`, `solver.add_constraint(c).post()`): where a bare expression posts nothing, show the call. The bullets work together in one model: state the conditions (ordering only for interchangeable items, max/abs rows only when the variable is minimised), bound the indices, and use the API list's names and argument order.
- When a lever is sound only under a condition, the bullet names the condition as information, not as a ban: symmetry breaking holds among items identical in data and role (not over positions, slots or times the problem already orders); pruning (fewer Booleans, narrower domains, fewer bits) is valid while it keeps every value a feasible solution can take; a one-hot for an optional choice sums to its use literal.
- Effect claims only when checked in the installed library (source, headers, docstrings, an exported LP or FlatZinc model); otherwise give the construct without the claim.
- Only what exists, general solver knowledge only: no problem names, no runner, image or licence facts, no API pitfalls (they go in the API list), no workflow advice. Satisfaction-only solvers get no objective bullet.
- Ground it in evidence: the solver's diagnosed slow or failing models and the idioms of its accepted ones. Verify every form like an API row, also combined in one small model, and record the runs and the claims checked in `references/modelling-evidence/<solver>.md`.

## Verification (mandatory)
1. Take signatures from the installed library itself: Python `dir()` and docstrings, `javap`, headers, crate source. Don't trust memory or the docs alone.
2. Run the minimal example in the solver's real environment; it must print 22 (satisfaction-only: the 8 SEND+MORE=MONEY digits).
3. Write a scratch program that uses every form listed in the API, and check that it compiles and runs.
4. Test any non-obvious semantics with a tiny model and enumerate the feasible pairs: reification direction and sign, index base, bound flags, what solve returns, whether a constraint must be posted explicitly (e.g. `m &= vec.all_different()` vs a bare call).
5. Grep the finished card for harness terms (entrypoint names, instance/outputs glue) and remove them.

## Budget
- Whole card: about 2.5–5 KB and under 60 lines, including the Efficient modelling section. Hard limits: 200 lines and 5000 characters, since some harnesses truncate.
- If over budget, cut API forms first (least used), never the example's essential glue.
- When shrinking, cut forms whose syntax is guessable from the name. Keep a form whose syntax is not obvious, even if it is rare (e.g. a quantifier over two variables, 2-D list indexing, collecting variables into an array type).

## Reference cards
Verified cards written with this skill (every example and listed form was run in the solver's environment):
[Aries](references/cards/aries_rust.md), [Choco (Java)](references/cards/choco_java.md), [Choco (Python)](references/cards/choco_python.md), [Chuffed](references/cards/chuffed_cpp.md), [Clingo](references/cards/clingo_asp.md), [clingo-dl (C++)](references/cards/clingo_dl_cpp.md), [clingo-dl (Python)](references/cards/clingo_dl_asp.md), [CP Optimizer](references/cards/cpoptimizer_python.md), [CPMpy](references/cards/cpmpy_python.md), [cvc5](references/cards/cvc5_python.md), [DIDP](references/cards/didp_python.md), [DOcplex](references/cards/docplex_cplex.md), [ECLiPSe](references/cards/eclipse_clp.md), [Essence'](references/cards/essence_prime_minion.md), [Exact](references/cards/exact.md), [Gecode](references/cards/gecode_cpp.md), [Gurobi](references/cards/gurobipy_python.md), [Hermax](references/cards/hermax.md), [Hexaly](references/cards/hexaly_python.md), [HiGHS](references/cards/highs_cpp.md), [Huub](references/cards/huub_rust.md), [IDP-Z3](references/cards/idp_z3.md), [JaCoP](references/cards/jacop_java.md), [JuMP](references/cards/jump_highs.md), [MaxiCP](references/cards/maxicp_java.md), [MiniZinc](references/cards/minizinc_gecode.md), [OptalCP](references/cards/optalcp_python.md), [OR-Tools CP-SAT (C++)](references/cards/ortools_cp_sat_cpp.md), [OR-Tools CP-SAT (Python)](references/cards/ortools_cp_sat_python.md), [Paramita](references/cards/paramita_python.md), [Parasol-e](references/cards/parasol_minizinc.md), [Picat](references/cards/picat.md), [Pindakaas](references/cards/pindakaas_rust.md), [PuLP](references/cards/pulp_cbc.md), [Pumpkin](references/cards/pumpkin_rust.md), [PyCSP3](references/cards/pycsp3_ace.md), [PySAT](references/cards/pysat.md), [Python-MIP](references/cards/python_mip_cbc.md), [SCIP](references/cards/scip_python.md), [SWI-Prolog CLP(FD)](references/cards/swipl_clpfd.md), [Yices (C)](references/cards/yices_c.md), [Yices (Python)](references/cards/yices_python.md), [Z3](references/cards/z3_python.md).

## Who writes it
Use a strong model, or write it yourself. Card writing takes judgement: what counts as general API versus a recipe, and which forms matter. Small models produce cards with wrong rows, recipes and harness leakage. Modellers that read the card can be small.

## Checklist
- [ ] Title line names the solver, language and paradigm
- [ ] Example: one-line data, the model built in a function from its data, one print, recommended style, prints 22 (or the SEND+MORE=MONEY digits) when run
- [ ] API: names in `code`, one form per concept, empty items omitted, no recipes, no harness glue
- [ ] Efficient modelling: opening line naming the engine, 5-7 verified bullets with the solver's own constructs and their effect, phrased as suggestions, at most 1260 characters
- [ ] Every listed form ran in a scratch program; non-obvious semantics tested
- [ ] Size within budget
