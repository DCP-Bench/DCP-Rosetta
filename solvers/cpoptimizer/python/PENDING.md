# Pending: the full CP Optimizer edition (CPLEX Optimization Studio)

The integration is certified on the **Community Edition** (`size-limited`): the cplex 22.2.0.1
wheel in the image carries the CP Optimizer Community Edition, and `readiness.json` records all
24 checks passing, including `licence_missing`. The steps below are for the **full edition**,
which removes the Community Edition's size limit. They need a machine with a CPLEX Optimization
Studio install (22.x), and are to be run there, not on this laptop (no Studio install here).

The licence to acquire is in [../LICENCE.md](../LICENCE.md).

## Steps, in order

1. Configure the Studio install, outside the repository (the install root, the directory that
   holds `cpoptimizer/`):

   ```sh
   python -m evaluation.licences set cpoptimizer /PATH/TO/CPLEX_Studio2211
   python -m evaluation.licences check cpoptimizer
   ```

   `check` must pass, and it solves the pilot with the Studio edition. Its output names the
   edition `licensed`; a `size-limited` result means the binding did not take effect.

2. Confirm the Studio executable is the one run. The evaluator sets `DCP_CPOPTIMIZER_EXEC` to
   `/run/licence/cplex_studio/cpoptimizer/bin/x86-64_linux/cpoptimizer` inside the container.
   Check that the path exists in the install:

   ```sh
   test -x /PATH/TO/CPLEX_Studio2211/cpoptimizer/bin/x86-64_linux/cpoptimizer && echo ok
   ```

3. Replace the placeholder refusal strings in `metadata.json` (`licence.errors`:
   "CPLEX Studio licence", "license has expired", "Cannot find a valid license") with the
   messages the Studio executable actually prints when refused. Read them from a run with a
   deliberately wrong licence path, and quote only the message, never a licence file. Keep each
   substring specific to a licence, so that a model error never matches.

4. Clear the Community Edition record and certify again with the Studio edition bound (the record
   is write-once):

   ```sh
   rm solvers/cpoptimizer/python/readiness.json
   python -m generation.readiness check --solver cpoptimizer_python --output solvers/cpoptimizer/python/readiness.json
   python -m generation.readiness verify --solver cpoptimizer_python --record solvers/cpoptimizer/python/readiness.json
   ```

   Its `licence_missing` check still runs without the licence (`DCP_LICENCE_CPOPTIMIZER=none`),
   so it passes only if the Community Edition still runs the model.

5. Freeze the image and certify once more (the lock changes the recipe):

   ```sh
   python -m evaluation.lock cpoptimizer_python
   python -m evaluation.build cpoptimizer_python
   rm solvers/cpoptimizer/python/readiness.json
   python -m generation.readiness check --solver cpoptimizer_python --output solvers/cpoptimizer/python/readiness.json
   python -m generation.readiness verify --solver cpoptimizer_python --record solvers/cpoptimizer/python/readiness.json
   ```

6. Confirm the whole integration, then delete this file:

   ```sh
   python skills/solver-setup/scripts/check_integration.py cpoptimizer_python
   rm solvers/cpoptimizer/python/PENDING.md
   ```

## Known unverified items (to settle in the steps above)

- The `large_model` check uses fixed-domain terms, because free Booleans exceed the Community
  Edition's search-space limit. A run with 3000 free Booleans on the Community Edition returned
  `execution_error` with the solver's message; the runner now maps that message to `unsupported`
  (run.py, `SizeLimit`), but that mapping has not been observed in a run. Confirm it.
- `minimization_step_one` is a one-step minimisation. The runner does not bound the objective
  itself, so the check tests the solver's proof, not a runner bound.
- The full edition's own limits (if any) and its behaviour on the knapsack and large checks are
  not measured.
