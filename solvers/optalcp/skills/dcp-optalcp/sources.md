# Sources

Checked 2026-11-04. "Verified" means run on the machine that day; "source" means read in the
published package text; "unverified" means not run against an academic or full edition
(no licence on the machine yet).

| Claim | Evidence | Status |
|---|---|---|
| Not on PyPI | `https://pypi.org/simple/optalcp/` returns 404 | verified |
| Python API installs from git at tag `v2026.11.0` (pinned 2026-11-09; first read at v2026.4.0) | `https://github.com/ScheduleOpt/optalcp-py` (downloaded at tag v2026.4.0, `optalcp` 2026.4.0) | source |
| Preview edition, install line | `https://optalcp.com/docs/Quick%20Start/python`; `https://github.com/ScheduleOpt/optalcp-py-bin-preview` (tag v2026.4.0; LICENSE.md) | source |
| Preview reports objective values only; solution values absent | Editions page `https://optalcp.com/docs/Quick%20Start/editions`; API README; probe below | verified |
| Academic edition: free for academic research and teaching, request needed, private repository | Editions page; `https://github.com/ScheduleOpt/optalcp-py-bin-academic` returns 404 to an anonymous request | source |
| Full edition: commercial licence, private repository | Editions page; `https://github.com/ScheduleOpt/optalcp-py-bin` returns 404 to an anonymous request | source |
| Binary lookup order (`OPTALCP_SOLVER`, `optalcp_bin`, `optalcp_bin_academic`, `optalcp_bin_preview`, `PATH`) | `optalcp/_solver.py`, `Solver.find_solver` (2026.4.0) | source |
| Preview binary has no licence server or network URL | `strings` over the Linux x86_64 preview binary (2026.4.0) shows no URL or licence string | source, indicative only |
| API surface used (`int_var`, `bool_var`, `interval_var`, `enforce`, `minimize`, `maximize`, `solve`, `SolveResult`, `Solution.get_value`, `is_present`, `end_before_start`, `no_overlap`, `sum`, `or_`) | `optalcp/_model.py`, `_expressions.py`, `_solution.py`, `_result.py` (2026.4.0) | source |
| `model.solve` takes parameters as a dict; `solutionLimit`, `timeLimit`, `nbWorkers`, `verifySolutions`, `randomSeed` | `optalcp/_model.py` (solve docstring), `_parameters.py` | source |
| `model.solve` takes no `printLog` argument | Probe error: `TypeError: Model.solve() got an unexpected keyword argument 'printLog'` | verified |
| Solver output goes to standard output | Probe output (log lines on stdout) | verified |

## Probe: Preview edition, solution values

Throwaway image built on `python:3.12.11-slim-bookworm` with
`pip install git+https://github.com/ScheduleOpt/optalcp-py-bin-preview@v2026.4.0`, run with
`--network none`. The model: two integers in 0..5 with `x + y == 5`, minimise `x`.

```
status proof: True
objective: 0.0 bound: 0.0
solutions: 1
solution_valid: None
solution object: True
is_present(x): False
get_value(x): None
get_value(y): None
```

The objective is right and every variable is absent, as the Editions page says. The academic
and full editions report values; they are unverified here.

## Unverified

- Every behaviour that needs a running academic or full edition: the no-good enumeration,
  `verifySolutions`, and the examples in `interfaces/python.md`.
- Whether the academic edition needs a network or a licence server at run time (the container
  has none). `python -m evaluation.licences check optalcp` answers it.
- The licence refusal text (for `errors` in metadata.json).
