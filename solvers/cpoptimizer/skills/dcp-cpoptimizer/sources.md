# Sources for `dcp-cpoptimizer`

Solver: IBM ILOG CP Optimizer 22.2.0.0 (CPLEX Optimization Studio 22.2). Binding: Python,
`docplex.cp` from docplex 2.32.264, with the cplex 22.2.0.1 wheel.

## Shared (SKILL.md)

- Solve statuses, objectives, and limits: `docplex/cp/solution.py` (status constants
  `SOLVE_STATUS_*`) and `docplex/cp/modeler.py` (`minimize`, `maximize`, `logical_or`), from the
  docplex 2.32.264 sdist (<https://pypi.org/project/docplex/2.32.264/>), read in the source.
- Community Edition as the free edition: the cplex 22.2.0.1 wheel
  (<https://pypi.org/project/cplex/22.2.0.1/>), whose `METADATA` describes it as the "Community
  Edition" and whose `.data/scripts/` holds `cpoptimizer`. Read from the wheel, not executed.

## Python (interfaces/python.md)

- `docplex.cp` API read from the docplex 2.32.264 sdist: `CpoModel` (`add`, `solve`,
  `get_objective`), `docplex/cp/expression.py` (`integer_var`, `binary_var`, `*_list`),
  `docplex/cp/config.py` (`context.solver.agent` defaults to `local`; `context.solver.local.execfile`
  defaults to `cpoptimizer` found on PATH; `context.params`), `docplex/cp/solver/solver_local.py`
  (the executable is run as a subprocess).
- Solution access (`get_value`, `__getitem__`, `get_objective_value`, `is_solution`,
  `get_solve_status`): `docplex/cp/solution.py`.
- Community Edition banner and version: the `cpoptimizer` executable's strings name "IBM(R) ILOG(R)
  CP Interactive Optimizer Community Edition" and "CP Optimizer 22.2.0.0" (read from the binary
  with `strings`; not executed on this machine).

## Community Edition limits (research, 2026-11-04)

- IBM community, "cplex oplrun says the problem size has exceeded but then proceeds to solve the
  problem anyway": <https://community.ibm.com/community/user/ai-datascience/discussion/cplex-oplrun-says-the-problem-size-has-exceeded-but-then-proceeds-to-solve-the-problem-anyway>.
  States the CPLEX optimisers' limit of 1000 variables and 1000 constraints, and a user report that
  "CP Optimizer Community Edition solves problems with search spaces up to 2^1000". The second is a
  forum report, not an IBM statement. No separate CP Optimizer variable or constraint count was found.
- IBM product page, CPLEX modeling:
  <https://www.ibm.com/products/ilog-cplex-optimization-studio/cplex-modeling>. States the
  Community Edition as "up to 1,000 variables and 1,000 constraints", without saying whether
  that applies to CP Optimizer separately.
- Academic edition: the community thread says unrestricted academic options exist
  (<https://ibm.co/2s0wqSa>); eligibility and sign-up were not confirmed.

Unverified: the limit that applies to CP Optimizer itself, and the exact refusal text. The
readiness run in the image is the evidence for both (see PENDING.md).

## Observed in the image

Run through the evaluator in a container built from the Python 3.12 image with docplex 2.32.264 and
the cplex 22.2.0.1 wheel (24 readiness checks, all passing on the Community Edition):

- Solving, enumeration, no-goods over declared variables, optimum pinning, timeouts and
  isolation behave as `interfaces/python.md` describes.
- Declared outputs must be named variables: the solution reports named variables only.
- An expression added as a constraint (`model.add(x + 1)`) raises in docplex with its own message,
  which the evaluator reports as `execution_error`.
- A model beyond the Community Edition's search space (3000 free Booleans) fails with
  `CP Optimizer Community Edition solves problems with search spaces up to 2^1000.` and a
  pointer to the full version. A fixed-domain sum of 3000 variables is accepted.

The `cpoptimizer` executable was not run directly on the host.
