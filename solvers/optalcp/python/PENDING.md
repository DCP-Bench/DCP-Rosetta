# optalcp_python: pending steps (licence_pending)

**Licence to acquire first:** the OptalCP academic edition (or the full edition for commercial
use). Steps are in [solvers/optalcp/LICENCE.md](../LICENCE.md). The Preview edition is not a
substitute: it reports no variable values.

Run these in order, from the repository root. Each step needs the licence configured:

1. Confirm the licence is configured and usable:
   ```sh
   python -m evaluation.licences check optalcp
   ```
   If this fails, the integration stays `licence_pending`.

2. Run the skill's hello-world, the tiny models of the solver-setup research step
   (satisfy, enumerate all, all optimal, maximise, minimise, infeasible) and one broken model,
   inside the image with the licence bound:
   ```sh
   docker run --rm --network none $(python -m evaluation.licences args optalcp) \
       --entrypoint python dcp-eval/optalcp_python:v1 -c 'import optalcp; print(optalcp.Solver.find_solver())'
   ```
   Then confirm each claim marked `unverified` in `solvers/optalcp/skills/dcp-optalcp/sources.md`
   and in `solvers/optalcp/python/CONTRACT.md`. Correct the skill or the runner where they differ.

3. Check the examples under the skill's assets, in the image with the licence mounted
   read-only where the image expects it (the same binding the evaluator uses):
   ```sh
   python skills/solver-setup/scripts/check_assets.py solvers/optalcp/skills/dcp-optalcp \
       --interface python --image dcp-eval/optalcp_python:v1 --network none \
       --mount ~/.config/dcp-rosetta/licences/optalcp:/run/licence/optalcp:ro \
       --env PYTHONPATH=/run/licence/optalcp
   ```
   The `coins-satisfy` example's expected line is `Total value: 50`.

4. Confirm the licence refusal text, if the solver refuses (for example an expired or
   unrecognised licence). Add a substring of its message, specific to licences, to `errors`
   in `solvers/optalcp/python/metadata.json`. Keep `OptalCP solver not found` as well.

5. Toy-problem rounds (solver-setup section 2.5): export with
   `python skills/solver-setup/scripts/run_toy_tests.py --export <workspace>/toy`, have a
   fresh agent write one program per problem in `<workspace>/round-1/models/` using only the
   skill, and check with `python skills/solver-setup/scripts/run_toy_tests.py --public
   <workspace>/toy --logs <workspace>/round-1/logs --cmd 'docker run --rm --network none
   $(python -m evaluation.licences args optalcp) -v <workspace>/toy:<workspace>/toy:ro
   -v <workspace>/round-1/models:/m:ro --entrypoint python3 dcp-eval/optalcp_python:v1
   /m/{problem}.py {instance}'`. Fix the skill until the suite passes, then write
   `solvers/optalcp/skills/dcp-optalcp/evals/evals.json`.

6. Standalone review (solver-setup section 3.1): a fresh agent reads only the skill, and the
   result is saved as `solvers/optalcp/standalone-review.json`. Run
   `python -m generation.skills validate --project solvers/optalcp/skills/dcp-optalcp` again.

7. Readiness (solver-setup section 3.3):
   ```sh
   python -m generation.readiness check --solver optalcp_python \
       --output solvers/optalcp/python/readiness.json
   ```
   `licence_missing` already passes on this machine: with `DCP_LICENCE_OPTALCP=none`, the run
   reports `licence_unavailable` (`OptalCP solver not found`). Set `"readiness_level": 2` in
   `metadata.json` only if the bug-class checks are added to `readiness_test.py`.

8. Register the pilot and run the full integration check, which must exit 0:
   ```sh
   python skills/solver-setup/scripts/check_integration.py optalcp_python
   ```

9. Delete this file, and commit the solver's files in one batch.

Notes on what may need changing once the edition runs:
- `run.py` passes `verifySolutions` and `nbWorkers` to `solve`; if the edition rejects either,
  remove it and rerun the checks.
- Enumeration re-solves after a no-good on the same `Model`. If the API rejects adding
  constraints after a solve, rebuild the model per solution instead.
