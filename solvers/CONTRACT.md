# The submission contract

What every model submitted to DCP-Bench Open must do, whatever the solver, language or
framework. Each integration realises it in its own terms, documented in the
`CONTRACT.md` of its folder (`solvers/<solver>/<interface>/`). Read this file first, then the integration's contract.

A solver skill, where one is given, says what the solver does; the contracts say what the runner does,
including any setting it forces on the solver and every fact about its container (paths,
environment variables, network, preinstalled packages). The skill's examples are
standalone programs, not submissions. Where the skill and a contract disagree about a
submission, the contract wins, and the skill is corrected if it is wrong about the solver.

**A contract is about plugging in, not about modelling.** It says how a model is handed
to the runner and how the runner reads it back, so that the evaluator can run and
validate it; with the contracts alone a modeller can write a submission the evaluator
accepts as well-formed, but learns nothing about how to model in the solver. So an
integration contract names the API only where the plumbing needs it (the entrypoint, the
container the outputs go back in, the call that hands over the objective) and holds no
worked model, no constraint, encoding or search advice, and no limitation of the solver
that is not about how the runner reads a submission. All of that is the solver skill's.

A submission is checked against a trusted reference
(`bench/dataset/<problem>/<problem>.cpmpy.py`) by the evaluator ([evaluation/README.md](../evaluation/README.md)).
`python -m generation.brief PROBLEM` prints the facts this contract refers to: the declared
outputs and their shapes, the objective direction, and every instance field with its shape.

## Input: one instance

- The model receives **one instance**: a JSON object whose fields and shapes the brief
  lists. Field values are integers, Booleans, strings, or arrays of these, possibly nested
  and possibly ragged (`unbindable_fields` in the brief names the ragged or mixed-type
  ones).
- The same model is run on **every instance** of the problem. Read every quantity from the
  instance: sizes, data, bounds that depend on data. Fixed mathematical constants are
  fine; a number that happens to be right for the example is not.
- The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.
- **Never embed an answer**, whether computed by running the reference, copied from it, or
  chosen by recognising which instance you were given.
- An instance may carry extra keys the brief does not list (`name`, `note`). Ignore them.
- Coordinates in the data may be 1-based while the integration's arrays are 0-based (or the
  reverse); the description says which, and the model shifts where they meet.

## Output: the declared outputs

- The model exposes a mapping from **each declared output name** to a value of the
  **declared shape** (a scalar, or a nested array with exactly the declared dimensions).
  Exactly those names: none missing, none extra.
- The brief prints each dimension as it is on the example instance (`[10]int`). A
  dimension that follows an instance field (`n`, the length of `demand`) follows it on
  every instance: size the output from the data, never from the brief's number.
- Every leaf is an **integer or a Boolean**. Floats and strings are rejected, never
  coerced; a Boolean may also be given as 0/1. The leaf kind follows the brief, not the
  description's wording: an output the brief shows as `int` must be an integer even where
  the statement speaks of yes/no, or the evaluator reports "Expected integer".
- The model may use any number of **auxiliary** variables. They stay private: only the
  declared outputs are reported, and two solutions count as **distinct only if they differ
  in a declared output**.
- **Constrain every output fully.** An output the model leaves free while the reference
  fixes it passes only if every value it can take is acceptable; it is usually a missing
  constraint.
- **Follow the description's output conventions**: 0- or 1-based numbering, the stated
  order, a fixed first element for rotation-invariant arrangements, integer versus
  Boolean. Breaking one is the usual cause of `invalid_solution` with the detail
  "Declared outputs cannot extend to a reference solution"; that detail can also mean a
  value out of the integration's range or a model that is too loose.
- **Wide values.** Many solvers hold 32-bit integers. A value that can exceed that (a
  ten-digit number) needs the integration's own mechanism for wide outputs, such as digit
  outputs; its `CONTRACT.md` says which, under `## Outputs`.

## Objective

- The brief gives the direction: satisfaction, minimize, or maximize.
- A satisfaction problem declares no objective. An optimisation problem declares **one
  integer objective** with that direction, built from the model's variables.
- The objective is **the problem's own value**: on every solution it takes exactly the value
  the description's objective has there. Do not scale it, add or drop a constant, or negate it
  to turn a maximisation into a minimisation; state the direction the brief gives. Equivalent
  objectives that give the same optimal solutions are still wrong if the values differ: every
  reported objective, including those of improving solutions during the search, is compared
  with the reference, and a mismatch is `objective_mismatch`.
- Do not bound the objective yourself (no `objective <= k` from a known optimum, no search
  for it in your own loop): proving the optimum is the runner's job.

## The runner's side

The integration's runner, not the submission, does the solving:

- It builds the model from the submission, solves it, and for an optimisation problem
  **proves the optimum** before reporting anything. A solution whose optimality was not
  proven within the time limit is reported as `timeout`, never as a result.
- To return several solutions it **pins the optimum** (for optimisation) and enumerates
  further solutions that differ in a declared output, up to the requested count. Fewer
  solutions than requested are fine only when the search space is exhausted.
- It serialises the declared outputs and reports one final status.
- It reports each final solution's objective in the problem's terms (the model's objective
  value), translating the solver's own value where that differs.
- Where the solver exposes them, it also reports each improving solution's objective while it searches,
  as an `incumbent` record ([evaluation/README.md](../evaluation/README.md)): evidence of how the search
  progressed, never a result. When the request asks (`incumbent_values`), each carries the solution's
  declared outputs too, and those must be solutions of the problem (not necessarily optimal). A
  submission does nothing for this.
- A request may carry an optional integer `seed`; the integration's runner passes it to its solver where the
  solver has one, and its `CONTRACT.md` says whether it is honoured. A submission does nothing for this
  either (Gecode's models read it with `dcp::seed()` only to seed a randomised branching).

So a submission **declares a model and nothing else**: it does not call the solver, print to
stdout, read or write files, take command-line arguments, or define its own `main`. Only the
one submission file is staged in the container; it cannot import a helper file of its own.

The one exception is a **standalone run**, where an integration's `CONTRACT.md` defines one
under `## Standalone run`: a header comment saying how to run the file, and a run block at its
end that the runner never executes. It makes the model a file a reader can copy from the
catalogue and run on their own machine.

## What the reference does not license

The reference is the specification, and translating its semantics is the work. But:

- never execute its solve tail;
- never carry over a constraint it keeps **commented out** between
  `<SYMMETRY_BREAKING_CONSTRAINT_START>` and `<SYMMETRY_BREAKING_CONSTRAINT_END>`, and add
  no ordering or symmetry breaking the description does not ask for: the evaluator
  enumerates solutions and compares them with the reference's, and such a constraint
  excludes some of them (`invalid_solution`, or `no_solution`);
- a missing or self-contradictory specification is a reference blocker to record, not
  something to work around.

## How it is checked

`python -m generation.manage evaluate --attempt ATTEMPT --model MODEL` runs the submission on
the run's instances and checks every reported solution against the reference. It looks for
a counterexample; an accepted model is one for which none was found.

| `reason` | Meaning | First thing to try |
|---|---|---|
| `invalid_solution` | A reported solution violates the reference: the model is wrong or under-constrained | A constraint missing or too weak; with "Declared outputs cannot extend to a reference solution", an output convention (above) |
| `suboptimal_solution` | A reported "optimal" solution is not optimal for the reference | The objective's direction or expression |
| `objective_mismatch` | The solutions are optimal, but the objective value reported for them (or for the improving solutions) is not the problem's | The objective is scaled, offset or negated: write the problem's own expression, in the brief's direction |
| `no_solution` | The model reported no solution where the reference has one (over-constrained, or wrong) | A constraint too strong, or ordering the description does not ask for |
| `invalid_output` | The reported outputs do not match the declared names or shapes, or too few distinct solutions without exhaustion | A declared name missing or extra, a shape wrong, a leaf of the wrong kind |
| `output_limit` | Too much output (8 MiB per stream) | Printing from the model |
| `compilation_error` | A compiled submission did not compile | The first error in `detail` |
| `execution_error` | The submission raised or crashed, or the runner could not read it (a missing entrypoint, a float or string output leaf); read `detail` | The message in `detail` |
| `execution_timeout`, `memory_limit` | Inconclusive; solutions checked before it were all accepted | Stronger propagation: a global instead of a decomposition, implied constraints, tighter domains, a better search order |
| `reference_timeout`, `reference_error`, `infrastructure_error` | Not the submission's fault | Record a blocker |

Iterate first with `python -m evaluation.check MODEL --problem P --solver S
--instance-count 2 --solution-limit 2`, which spends no attempt; a second solution often
exposes a reading looser than the reference's. A top-level `accepted` can hide skipped
instances, so read the per-instance results. Instance IDs are `example` and `json:N`,
where `N` is the 0-based position in the problem's instance file; a row identical to the
example or to an earlier row gets no ID of its own, so the first selectable row is not
always `json:0`.

## Mapping checklist

Every integration's `CONTRACT.md` answers these, under these headings, so a modeller can map
this contract onto the integration, and solver-setup knows what a new runner must define:

| Heading | Question |
|---|---|
| `## Submission file` | Which file is submitted (extension), and what may it contain or import? |
| `## Entrypoint` | Which function, predicate or item does the runner call or read, with what signature? |
| `## Instance` | In what form do the instance fields arrive (types, index base, strings, name changes)? |
| `## Outputs` | How are the declared outputs handed back (container, keys, allowed value kinds)? |
| `## Objective` | How is the objective handed to the runner (the one call or item that sets it), and how does the runner read its value back? Not how to encode one |
| `## Solving` | Which solver settings the runner forces; how it maps the solver's status to a result; how it rules out a reported solution to find the next and decides the search is exhausted; how the time budget becomes `timeout`. What a modeller needs to predict the result, not the solver's internals |
| `## Compilation` | Is the submission compiled, and under which budget? |
| `## Environment` | Image, language and solver versions; edition or licence limits and the error they give; what is available to import (JSON library included); binary paths, environment variables and network inside the container |
| `## Traps` | What this runner rejects or misreads in a submission that the generic contract does not predict. The solver's own limits (unsupported constraints, integer width, slow encodings) belong in the solver skill |
| `## Skeleton` | The frame of a submission with the model left out: the entrypoint reading one instance field, a placeholder where the variables and constraints go, the call that posts a constraint, and the outputs and objective handed back. No constraint and no decision variable beyond the one output it hands back; the standalone header and run block are `## Standalone run`'s |

`## Standalone run`, where an integration has one, gives the header and run block and the
variant for a problem whose instance file is `[]`; it holds no model either.
