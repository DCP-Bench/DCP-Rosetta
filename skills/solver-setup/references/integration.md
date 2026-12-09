# Integration files

What an integration folder `<integration>/` holds besides the standalone skill (`solvers/<solver>/<interface>/` beside the solver's skill), in build order. Full protocol: `evaluation/README.md`; readiness: `generation/AGENTS.md`; enforced rules: `tests/test_solvers.py`.

## Contents

1. [Who converts the instance](#1-who-converts-the-instance): decide this first
2. [`Dockerfile`](#2-dockerfile)
3. [`run.py`](#3-runpy)
4. [`metadata.json`](#4-metadatajson)
5. [`CONTRACT.md`](#5-contractmd)
6. [`readiness_test.py`](#6-readiness_testpy)
7. [Once certified](#7-once-certified)

Check the files as you go (PASS/WARN/FAIL per rule, exit 1 on failure; behaviour is
left to `readiness_test.py`):

```bash
python <this-skill>/scripts/check_integration.py ID --static   # while building; no Docker needed
python <this-skill>/scripts/check_integration.py ID            # at the end; also verifies readiness.json
```

## 1. Who converts the instance

Every model for this integration inherits this choice, so pick the pattern closest to how the standalone skill already models:

| Pattern | Who converts | Used by |
| --- | --- | --- |
| The model reads the dict | the submission, via `instance["n"]` | `cpmpy_python`, `ortools_cp_sat_python`, `z3_python` |
| The framework binds it | `run.py`, feeding each JSON key to the framework's data API | `minizinc_gecode` |
| A harness parses it | code baked into the image hands the parsed object to a fixed entrypoint | `ortools_cp_sat_cpp` |

When the input is generated source (facts for an ASP grounder, a bespoke data file), either the submission or `run.py` emits it; that choice is the contract for every model. Conversion happens inside the container, and only one submission file is staged: shared conversion code goes in the image or `run.py`, and a design needing more files is unsupported (report it).

`instance_binding` in `metadata.json` says what the runner can bind, so `generation.next_work` withholds only the pairs it never could:

| Value | Use when | What happens |
| --- | --- | --- |
| omitted (`"any"`) | the submission reads the instance itself | nothing is withheld |
| `"rectangular_uniform"` | the data interface takes only rectangular arrays of one type | pairs with ragged or mixed-type fields are withheld |
| `"reshaped"` | `run.py` reshapes fields itself (padding, splitting) | `run.py` defines `refusal(name, value)` to say what it cannot bind; see `essence_prime_minion`, `idp_z3` |

`generation.brief` imports `refusal()` on the host, so it must not import the solver or
write to stdout. It covers reshaping only; a string field is refused at run time, when
the model declares it. Do not use the brief's generic `unbindable_fields` instead: it is
not per integration and was wrong for several runners.

When the framework binds the data (a typed modelling language):

- **Bind only the fields the model declares.** Instances carry strings (`name`, `note`)
  and data a given model may not use; binding every key fails those instances.
- **Offer derived sizes.** Finite index sets cannot change size between instances, so let
  the model declare optional sizes per field (`F_dim1`, `F_dim2`), pad ragged lists and
  offer their lengths (`F_len`), and split mixed-type rows into one field per column.
- **Escape reserved words.** For a field or output named like a keyword (`matrix`, `E`),
  let the model write `name_`, and map it back on input and output.

## 2. `Dockerfile`

- Pin the base image by digest and every dependency by version, so a rebuild on
  another machine installs what was certified:
  - Python packages: while setting up, `pip install` them by version. Once the image
    passes readiness, run `python -m evaluation.lock ID`, which freezes the image and
    writes the hashed `requirements.txt` beside the Dockerfile, and switch to
    `COPY <integration>/requirements.txt /opt/requirements.txt` and
    `RUN pip install --no-cache-dir --require-hashes --only-binary=:all: -r /opt/requirements.txt`
    (drop `--only-binary=:all:` when the lock says a package has no wheel). Then
    rebuild and certify again: the lock changes the recipe.
  - Debian and Ubuntu packages: `COPY --chmod=0755 solvers/apt-snapshot.sh
    /usr/local/bin/apt-snapshot` once per stage, and start every apt RUN with
    `apt-snapshot <UTC time, YYYYMMDDTHHMMSSZ> && apt-get update`, using the time
    you first build that RUN. Pinned versions then stay installable after the
    mirrors move on.
  - Downloads: by checksum, preferably `sha256sum -c` after the download (older
    builders such as podman 3.x reject `ADD --checksum=`); unpack archives with
    `tar --no-same-owner`, as an archive's owners may not exist in a rootless build;
    source checkouts at a fixed tag or commit; Rust with a committed `Cargo.lock` and
    `--locked`.
- It runs unprivileged, read-only, without network, with bounded scratch space;
  compilation happens inside it, within its own budget.
- Check `.dockerignore` before relying on a build file; never widen the context to
  datasets, references, credentials or models.
- The final `ENTRYPOINT` runs the intended runner.
- It never holds a licence: no `--mount=type=secret`, no copied key file. A licensed
  solver declares `licence` in `metadata.json` and the evaluator binds it at run time
  ([licences](licences.md)); `check_integration.py` rejects both.

## 3. `run.py`

The protocol is in `evaluation/README.md`. In short:

- Read `/input/model.<ext>` and `/input/request.json`; write JSONL `solution` records
  with `values` (and, for an optimisation, `objective`), then exactly one `status`; log to
  stderr. Reuse `runner/runtime.py`.
- Report improving solutions as `incumbent` records while the solver optimises, where it
  exposes them (a solution callback, a log line, an incremental loop the runner drives).
  When the request says `"incumbent_values": true`, give each one its declared outputs as
  `values`, read the way the final solution's are; never read them otherwise (it costs search
  time). Only a solver that reports nothing before its proof (core-guided MaxSAT, a labelling
  that returns the optimum first) has no incumbents; say so in `CONTRACT.md`.
- Return explicit `unsupported`, `error` and `compilation_error` statuses.
- Never invent solutions, alter the submission or emit more solutions than requested;
  fewer only with `complete` (search exhausted).

Each rule below fixes a bug a campaign found; the readiness check that catches it is in
brackets ([section 6](#6-readiness_testpy)).

- **Prove the optimum before emitting** (`optimization_timeout`). Know whether there is an
  objective before solving, so every kill, crash and deadline path does too. On a timeout
  before the proof, emit no solutions, only `timeout`: the evaluator checks solutions
  first, so an unproven incumbent is rejected as suboptimal, not inconclusive.
- **Report objectives in the problem's terms** (`objective_values`, `incumbents`,
  `incumbents_maximize`). Every `objective`, on a solution or an incumbent, is the value of
  the model's objective, which is the problem's own. Find out from the docs and a test what
  the solver itself reports, and convert: a solver that only minimises reports a
  maximisation negated (Z3's `Optimize` keeps `maximize(e)` as `-(e)`, CBC prints its
  internal minimised value); preprocessing drops the objective's constant (PuLP keeps it
  apart); a MaxSAT solver reports the cost of the soft clauses it falsified, from which the
  objective follows only with the offset and direction the model's encoding implies. Where
  no conversion is reliable, compute the value from the solution itself with the model's
  objective expression. Write the conversion down in `CONTRACT.md` under `## Objective`.
- **Parenthesise a re-posted objective** (`optimum_enumeration`). To enumerate at the
  optimum, post `(objective) = optimum`; where a sum or quantifier extends as far right as
  possible, the appended text is otherwise swallowed.
- **Check that a strict-bound call is strict** (`minimization_step_one`). When the runner
  bounds the objective itself, confirm from the docs and a test whether "better than the
  bound" is strict; an off-by-one skips the optimum.
- **Count distinct declared outputs** (`auxiliary_free_distinct`). A free auxiliary
  variable makes the solver repeat outputs; deduplicate on the declared outputs and
  re-solve with a nogood per assignment until the count is reached or search is exhausted.
- **Use the solver's own solution checker if it has one.** ACE accepted wrong tuples for a
  product of four or more variables; reject such a solution and keep searching.
- **Report a failure, never a timeout** (`error_detail`). A crash, out-of-memory,
  reserved-identifier or compile error returns `error` or `compilation_error` with the
  tool's own message. Find where the solver hides it (a log file, stdout, a verbose flag)
  and forward it; without it, modelling agents cannot fix their model.
- **Send the solver's stdout to stderr** (`stray_stdout`); the protocol owns stdout.

## 4. `metadata.json`

Copy an existing `solvers/*/metadata.json` (JSON) and use only the keys below:
readiness, evaluation and the website read them.

```json
{
  "id": "framework_language",
  "name": "CPMpy (Python)",
  "language": "python",
  "framework": "cpmpy",
  "solver": "ortools",
  "paradigms": ["cp"],
  "image": "dcp-eval/framework_language:v1",
  "extension": ".py",
  "enumeration": true,
  "readiness_level": 2,
  "protocol_version": 1
}
```

| Key | Rule |
| --- | --- |
| `id` | Required. Lowercase letters, digits and underscores; unique and stable. Skill names use hyphens instead. |
| `image` | Required. `dcp-eval/<id>:v1`. |
| `extension` | Required. The submission's file extension. A new one needs an `EXTENSION_LANGUAGE` entry in `generate_site.py`. |
| `enumeration` | Required. Literal Boolean. |
| `optimization` | Add `false` only when the integration genuinely cannot optimise. |
| `compilation` | Add `true` only when submissions are compiled. |
| `readiness_level` | `2` for every new integration; it adds the bug-class checks. Existing integrations without the key are at level 1 until upgraded. |
| `instance_binding` | See [section 1](#1-who-converts-the-instance). |
| `licence` | Only for a solver that needs a licence; see below and [licences](licences.md). |
| `name` | What the website shows (it never shows `id`). See the naming rules below. |
| `framework` | The package name (`cpmpy`, `docplex`, `pychoco`). |
| `solver` | The backend. Needs a display label in `BACKEND_NAMES` in `generate_site.py`, unless `name` already contains it. |
| `language` | What a submission is written in; sets the website's label and syntax highlighting. A new value needs a row in `LANGUAGES` in `generate_site.py` (use `plaintext` when highlight.js has no grammar for it). |
| `paradigms` | Required. IDs from `solvers/paradigms.json` for the paradigm a **submission is written in**, not the backend's technology: CP-SAT is `["cp"]`. Several tags when a submission really belongs to several (`swipl_clpfd` is `["cp", "clp"]`). A new tag goes into `solvers/paradigms.json` in the same commit. |
| `protocol_version` | `2`: solution records of an optimisation carry `objective`. Integrations at `1` predate it and are upgraded as they are re-certified. |

`optimization`, `compilation` and `enumeration` select the required readiness checks:
never declare an untested capability.

**`licence`** says what the evaluator binds into each run. It never says where the
licence is on a machine or what it contains:

```json
"licence": {
  "id": "hexaly",
  "kind": "file",
  "target": "/run/licence/license.dat",
  "env": {"HX_LICENSE_PATH": "/run/licence/license.dat"},
  "without": "unavailable",
  "errors": ["Cannot open file", "LICENSE_KEY", "license has expired"]
}
```

| Field | Rule |
| --- | --- |
| `id` | The licence, shared by every binding of the solver: the solver's name. |
| `kind` | `file` (a key file), `directory` (a licensed install, such as CPLEX Studio) or `server` (a licence-server client file; also give `port`, the server's default). |
| `target` | Under `/run/licence/`. Point the solver at it with `env`, or with the runner's own call (Hexaly `HxVersion.set_license_path`, docplex `execfile`). |
| `env` | Variables the solver reads (`HX_LICENSE_PATH`, `GRB_LICENSE_FILE`). |
| `without` | `unavailable`, or `size-limited` when a free edition runs without it. |
| `errors` | Substrings of the solver's own licence-refusal messages, read off real runs: without the licence, and with an expired or wrong one when you can. Any failure message (status detail, or a crash's last stderr line; never a banner) mentioning a licence (`licen`) counts anyway; list the ones that don't (a bare `Cannot open file [...]`). Make them specific: a model error must never match. |

A `server` licence also needs `runner/licence_relay.py` copied into the image, with
`licence_relay.start()` called in `run.py` before the solver reads its licence.

**Naming** (enforced by `tests/test_solvers.py` and `tests/test_site.py`; renaming is
cheap, since `name` is not in the readiness record):

- A library that drives one solver is named after the solver, with the host language in
  brackets: `CPLEX (Python)`, `Choco (Python)`, `OR-Tools CP-SAT (C++)`.
- A modelling layer over several solvers is named after the layer: `CPMpy (Python)`,
  `PuLP (Python)`, `JuMP (Julia)`.
- A system with its own language stands alone: `MiniZinc`, `Picat`, `clingo`,
  `SWI-Prolog`. When the language and the system that runs it have different names, the
  language is the `name` and the system goes in `solver`.
- Brackets hold only the host language. Neither the paradigm nor the backend goes in the
  name; the website prints the backend beside it (`MiniZinc · Gecode`).
- Names are distinct.

## 5. `CONTRACT.md`

Tells modellers how this runner realises `solvers/CONTRACT.md`. The model-generator
reads it beside the standalone skill; a model attempt refuses an integration without it.

- Use exactly the headings of the *Mapping checklist* in `solvers/CONTRACT.md`:
  `## Submission file`, `## Entrypoint`, `## Instance`, `## Outputs`, `## Objective`,
  `## Solving`, `## Compilation`, `## Environment`, `## Traps`, `## Skeleton`. Follow
  `solvers/cpmpy/python/CONTRACT.md` as a model.
- State what `run.py` does, not what you meant it to do: signatures, how the instance is
  represented, the output container, the objective form, the settings the runner forces.
- Every fact about the container (binary paths, environment variables, network,
  preinstalled packages) goes under `## Environment`, never into the standalone skill.
  For a licensed solver, that includes where the licence is bound, and that a run without
  it is `licence_unavailable`.
- `## Skeleton` is the frame of a submission with the model left out: the header, the
  entrypoint reading one field, a comment where the variables and constraints go, one
  output and the objective handed back, and the run block. Link the pilot fixture
  ([section 7](#7-once-certified)) for a complete submission rather than copying it in.
- A contract is about plugging in, not modelling. Leave out what `solvers/CONTRACT.md`
  already says and everything the standalone skill teaches: no worked model, no encoding,
  constraint or search advice, and no solver limitation that is not about how the runner
  reads a submission (an unsupported constraint, integer width, a slow encoding go in the
  skill). An agent given the contracts but not the skill must learn how to plug in, and
  nothing about how to model; `check_integration.py` warns at more code than a frame needs.

### Entrypoint and standalone run

Models are read by people on the catalogue site and run on their own machines, so design
the entrypoint and the `## Standalone run` section (header and run block, see
`solvers/CONTRACT.md`) for a reader, in the solver's own idiom:

- `create_model(instance)` returns two values, the model and its outputs. The model
  carries all of it, objective included, the way the library holds a model: a problem
  object with its objective, a solver with the objective set, or a formula such as a
  weighted CNF. Where the library cannot hand the objective back, the runner records it
  (for example by wrapping the method that sets it) rather than asking for a third value.
- A solver with no optimiser in its API takes satisfaction problems only: set
  `"optimization": false` in `metadata.json` and record the optimisation problems as
  blockers. Do not emulate an optimiser in the runner or the run block.
- Write the run block from the library's own examples: create or load the solver, solve
  once, print each output. No helper functions. Import only what the file uses, inside the
  block; when the kind of model is fixed (satisfaction or optimisation, the type of its
  outputs), the block may differ per model so that it imports and does no more than that
  model needs. Read values with the library's call for a list of variables where it has
  one, reshaped to the output's shape.
- The header names everything a reader must install to run the file, and the commands
  work on a clean machine: try them.
- Before converting the models of an integration, show the person you work with one
  satisfaction and one optimisation example in full, with what each prints, for
  confirmation. Have independent reviewers read them first.

## 6. `readiness_test.py`

Adapt `solvers/cpmpy/python/readiness_test.py`, which implements every check below with
a trusted reference. It drives the real evaluator against the built image, prints a JSON
object of check name to Boolean, and exits nonzero on any failure. Each check must be
able to fail, with its submission in this integration's own form.

**Required at every level:** `satisfaction`, `changed_instances`, `malformed_output`,
`empty_output`, `timeout_cleanup`, `isolation`, `missing_image`; `minimization` and
`maximization` (or `unsupported_optimization`); `enumeration` (or
`unsupported_enumeration`); `compilation_error` when compiled.

**Added at `readiness_level: 2`**, because tiny `x + y` models never reach the runner
bugs real models hit:

| Check | Required when | Bug class | The submission, and what must happen |
| --- | --- | --- | --- |
| `output_shapes` | always | outputs the runner cannot carry | a three-level integer array, a Boolean matrix and a value beyond 32 bits: accepted, or `unsupported` with the limit documented under `## Outputs` |
| `instance_shapes` | always | instance binding | ragged rows, rows of mixed types, an unused string field and `name`/`note`, on two instances of different shapes: accepted (for `rectangular_uniform`, the refusal the contract documents) |
| `error_detail` | always | errors hidden as timeouts or bare exit codes | a submission that makes the solver or its library raise: `execution_error` with that tool's own message in the detail |
| `stray_stdout` | always | output corrupting the protocol | a submission that prints: accepted |
| `large_model` | always | stack and recursion limits | a sum over 3000 Booleans, used as an output: accepted within 120 s |
| `optimization_timeout` | it optimises | an unproven optimum emitted when time runs out | an easy reference; the submission adds an unrelated hard part to its objective (a Golomb ruler), so a solution comes fast but cannot be proven within a 3 s budget: `execution_timeout` with **zero solutions received** |
| `minimization_step_one` | it optimises | an off-by-one bound in a runner that bounds the objective itself | a minimisation whose first solution is exactly optimum + 1 (steer the search there if the runner does branch and bound): accepted |
| `auxiliary_free_distinct` | it enumerates | duplicate outputs from free auxiliaries | a free auxiliary variable outside the outputs, `solution_limit=3`: accepted with 3 distinct solutions |
| `objective_values` | it optimises | the solver's internal objective reported instead of the problem's | a maximisation whose objective has a constant term (`3 + x + y`) and a minimisation with a negative optimum: accepted, with every solution's `objective` the reference's optimum |
| `incumbents`, `incumbents_maximize` | it reports incumbents | incumbents on the solver's scale, in the wrong direction or missing the optimum | a minimisation and a maximisation, each with a first solution that is not optimal: `improving_incumbents(result)` (strictly better each time, the last the optimum) |
| `incumbent_values` | it reports incumbents | incumbents without their values when asked, or values that are not the solution found (read from the wrong solution, the wrong names) | the minimisation of `incumbents` evaluated with `incumbent_values=True`: `incumbents_with_values(result)` (every incumbent carried values, and the evaluator accepted each as a solution) |
| `optimum_enumeration` | it optimises and enumerates | a re-posted objective parsed or pinned wrongly | a compound objective (a sum) with ten optima, `solution_limit=3`: accepted with 3 solutions checked |

**Licensed integrations** (any level) also need `licence_missing`: run a valid model with
`DCP_LICENCE_<ID>=none` in the environment, so the solver runs without its licence. It
passes when the run does what `without` declares: for `unavailable`, the result's reason is
`licence_unavailable`; for `size-limited`, the model is accepted and the result's `licence`
is `size-limited`. This check runs without a licence, so do it while the licence is still pending ([licences](licences.md#5-readiness-check-licence_missing)).

Full list: *Integration readiness* in `generation/AGENTS.md`.

## 7. Once certified

**Register the pilot**, which `tests/test_solvers.py` requires of every integration with
a `readiness.json`: add it to `PILOTS` with a fixture model under `tests/fixtures/`;
unless it cannot optimise, add it to `MAXIMIZATION_SWAPS` with the fixture's
minimise/maximise spelling; and name it by its `name` in `README.md`.

**Re-certify after a change.** The record binds the image identity, the hashes of
`run.py`, `Dockerfile` and `readiness_test.py`, and every `metadata.json` field except
`name` and `paradigms`. Changing any of them, or rebuilding the image (image IDs are not
reproducible), invalidates it. The record is write-once:

1. Rebuild. While models are evaluated on `:v1`, test the fix on a separately tagged
   image and rebuild `:v1` only once nothing runs on it.
2. Delete `readiness.json`.
3. Run `generation.readiness check`, then `verify`.
