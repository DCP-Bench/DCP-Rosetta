# external_eval

Runs coding agents on a benchmark from outside this repository, once with a solver skill
and once without, and has the benchmark's own validator judge what they hand in. It tests
the standalone solver skills (`solvers/<solver>/skills/dcp-<name>/`), which know nothing of
this repository. The submission contract, the brief and `skills/model-generator` are not
involved.

## What a trial is

One trial is one fresh headless agent session on one problem, for one solver, one arm
(`skill` or `no-skill`), one model and one seed.

1. `workspace.py` builds a folder with `TASK.md` (the statement), an empty `submission/`,
   and `./run-submission`. In the `skill` arm it also holds the solver skill, where the
   harness looks for project skills. Nothing else differs between the arms, and the prompt
   (`prompt.md`) never mentions a skill.
2. The harness starts the agent in that folder. The agent writes `submission/run.sh` and
   whatever it calls, and may test with `./run-submission` as often as it likes.
3. `judge.py` copies `submission/` into a fresh container of the solver's image, under the
   evaluator's isolation (no network, read-only image, no capabilities), runs `sh run.sh`,
   and reads a JSON object from standard output. `./run-submission` goes through the same
   function.
4. The benchmark's validator, which the agent never sees, accepts or rejects that solution.
   It runs in a container too: no file of a downloaded benchmark runs on the host.

The agent gets one submission and no feedback from the judge.

## Setting up ASP-Bench

The archive is not in this repository, and its author encrypts it against training
contamination, so keep the extracted files out of git. `external_benchmarks/` is ignored.

```sh
mkdir -p external_benchmarks/asp-bench-v1.1 && cd external_benchmarks/asp-bench-v1.1
curl -sSL -o DATA.zip https://zenodo.org/api/records/21361367/files/DATA.zip/content
unzip -P <password from Section 5.1 of arXiv:2602.01171> DATA.zip -d data
```

Then check the archive and the judge without any agent (needs the `clingo_asp` image):

```sh
python -m external_eval selftest --data external_benchmarks/asp-bench-v1.1/data
```

It runs every reference solution through the judge and expects all of them accepted, and
it gives every redacted example to its validator and expects all of them rejected.

## Running

```sh
python -m external_eval run --data external_benchmarks/asp-bench-v1.1/data \
    --solvers clingo_asp,picat --tiers hard --limit 16 --models haiku --dry-run
```

prints the trials, the harness command and the prompt. Without `--dry-run` it needs
`--work-root` and `--run-id`:

```sh
python -m external_eval run --data external_benchmarks/asp-bench-v1.1/data \
    --solvers clingo_asp,picat --tiers hard --limit 16 --models haiku \
    --work-root ~/dcp-external-runs --run-id pilot-1 --jobs 4
```

`--work-root` has to lie outside every repository. A workspace under this checkout would
start each session with this repository's `AGENTS.md`, and the runner refuses it.

A run is `<work-root>/<run-id>/`: `manifest.json` (settings, commit, image and skill
digests), one folder per trial under `trials/` (workspace, `transcript.jsonl`,
`verdict.json`), and `report.json`. A trial with a verdict is never run again, so the same
command resumes an interrupted run. A runner holds a lock on `runner.lock` while it works,
and a second runner on the same run exits before starting a session: two at once rename
each other's trial folders. `judge` judges the trials of a run again from their
workspaces, and `report` prints the table.

`--harness reference` hands in the benchmark's own solutions instead of starting an agent.
It costs nothing and exercises the workspace, the judge and the validators.

## Reading a verdict

| `status` | Meaning |
| --- | --- |
| `accepted` | the validator accepted the printed solution |
| `rejected` | the validator rejected it; `detail` has its message |
| `no_submission` | no `submission/run.sh` |
| `no_solution`, `run_error` | no JSON object on standard output; `run_error` when `run.sh` also failed |
| `timeout` | `run.sh` exceeded `--run-timeout` |
| `validator_error`, `infrastructure_error` | not the agent's doing; look before counting it |

A session that never reached the model (an expired login, a usage limit, an API error), or
whose `./run-submission` could not start a container, is a `harness_error`. It gets `harness_error.json` and no verdict, the run starts no further
trial and exits with code 2, and repeating the command runs the trials still owed.

An accepted verdict carries two audit flags, and the report counts accepted trials with
either as `flagged`. `mentions_solver` is false when no file of the submission names the
solver. `solution_in_files` is true when the printed solution is written out in a file.
They are signs to look at, never verdicts: the one way to know a model computed the answer
is to read it. `session.skill_used` says whether the transcript shows the skill being
opened, and `session.loaded` lists the skills, plugins and MCP servers the session started
with, which shows whether anything from the user's own configuration got in.
`session.outside_paths` lists the absolute paths outside the workspace that the session's
tool calls named, and the report's `outside` column counts the trials with any. The
benchmark's own solutions are on the same disk, so every entry there is worth reading.

## What ASP-Bench needs

- **Redacted examples.** Every statement prints a JSON example of the output. In v1.1 the
  validator accepts that example as the solution for 37 of the 128 statements, 33 of them
  in the hard tier (`selftest` prints the count). Examples that are not valid JSON leak too:
  some print the optimum, and the hard zebra puzzle prints most of the true first house.
  By default every value in an example under "Output Format" is replaced by its type
  (`<number>`, `"<string>"`, `<boolean>`, with only strings in quotes); keys, `<...>`
  placeholders and choices written as `"a" | "b"` stay. In an example that parses as
  JSON, a list keeps the first entry of each kind followed by `...`, except a list of
  scalars of different kinds, such as an edge `[u, v, weight]`, which keeps them all.
  `selftest` fails if a value is left or a redacted example is accepted.
  `--examples original` gives the statements as published.
- **One instance.** A statement carries its instance in the text, one per variant, so a
  model fitted to that instance cannot be told from a general one.
- **Free-form output.** Solutions are nested JSON with strings, so a submission formats its
  own output. For clingo that takes a few lines of Python around the program.

## Limits

- The Claude Code flags come from `claude --help` (2.1.286). A session gets seven tools
  (Bash, Read, Write, Edit, Glob, Grep, Skill), so no web, no subagents and no second
  shell, and `./run-submission` is the one command that runs anything; read-only shell
  commands such as `ls` pass. Start-up events confirm what loads: those tools, the solver
  skill in its arm only, the CLI's built-in skills and plugins in both arms, no MCP server,
  no hook. This was checked on two Haiku sessions only (one task, both arms, both accepted,
  no denial, no path outside the workspace), so keep reading
  `session.result.permission_denials` and `session.outside_paths` in a sweep. A session
  that is refused a command is told not to retry and hands in code it never ran: the first
  smoke test failed in both arms that way, on `sh ./run-submission`.
- A skill that is installed is not always opened. `session.skill_used` and the `skill used`
  column say how often it was, and the prompt does not mention skills.
- The alias `haiku` resolved to `claude-haiku-4-5-20251001`. Pass full model names to
  `--models` for anything reported.
- The CLI needs its own login (`claude auth login`) or `ANTHROPIC_API_KEY`. Started from
  inside a Claude Code session, the runner drops that session's variables, so a child
  never borrows the host's login.
- Sessions run on the host, in their own folder. The flags keep the agent's file tools in
  that folder, and the transcript shows what it read; a container around the whole session
  would be stronger.
- Sessions use whatever account the CLI is logged in with, so a sweep spends that
  account's usage.
- On Windows, Docker Desktop refuses a process of Low integrity, and a program started
  from a folder labelled Low integrity runs at it. A Codex sandbox grant puts that label
  on a repository (`icacls <folder>` shows `Mandatory Label\Low Mandatory Level`), and
  then `.venv\Scripts\python.exe` cannot reach Docker. Run the runner with a Python outside
  the repository, such as a venv elsewhere whose `.pth` file adds this venv's
  site-packages.

## Adding to it

- **A solver**: an entry in `judge.SOLVERS` with what its image offers a submission. Check
  each claim in the image first (`docker run --rm --entrypoint sh <image> -c '...'`).
- **A benchmark**: a module with `tasks`, `statement`, `validate` and
  `reference_submission`, like `aspbench.py`, registered in `__main__.BENCHMARKS`.
- **A harness**: a class in `harnesses.py` with its headless command, the folder it reads
  project skills from, and how to read its transcript.
