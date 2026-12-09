# yices_c: how this integration realises the submission contract

Read [the submission contract](../../CONTRACT.md) first; this file only says how Yices 2 in C
expresses it. Runner: [run.py](run.py), which compiles the submission together with the prebuilt
driver [c/driver.c](c/driver.c) and runs the binary; the driver owns `main`, solving, enumeration
and printing. The solver skill ([skills/dcp-yices/SKILL.md](../skills/dcp-yices/SKILL.md), C API in
[interfaces/c.md](../skills/dcp-yices/interfaces/c.md)) covers `yices.h`.

**This integration is for satisfaction problems only.** Yices 2 has no optimiser in its API and
the driver adds none (`"optimization": false` in [metadata.json](metadata.json)). Do not write a
model for a problem whose brief declares an objective.

## Submission file

One C file, `model.c`, compiled as C (gnu11) next to the driver. It includes `<yices.h>` and
`<cjson/cJSON.h>` itself, may include `<gmp.h>` and the C standard library, and defines
`create_model`. It must not call `yices_init`, `yices_exit` or `yices_reset` (the driver does), and
it does not check the context, read or write files, or print to stdout. Only this file is staged.

The runner compiles it with `-DDCP_ROSETTA`, so everything under `#ifndef DCP_ROSETTA` (the
standalone run block and its `main`) is left out, and with `-include /opt/c/dcp.h`
([c/dcp.h](c/dcp.h)), which includes `<gmp.h>`, `<yices.h>` and `<cjson/cJSON.h>` and declares the
entrypoint.

## Entrypoint

```c
context_t *create_model(const cJSON *instance, cJSON *outputs);
```

A function with external linkage and exactly this signature (another is a compile error). The
driver calls it once, after `yices_init()`. It creates the terms, creates a context (with
`yices_new_context(NULL)`, or from a configuration such as `yices_default_config_for_logic`),
asserts the model into it with `yices_assert_formula`, adds the declared outputs to `outputs`, and
returns the context. The driver then checks that context and asserts its no-goods into it, so the
context must accept assertions after a check: the default mode (push-pop) does, a `one-shot`
context does not (`error`).

## Instance

`instance` is the request's `instance` object as a cJSON object, keys as in the brief, arrays as
nested cJSON arrays (0-based as stored, ragged rows as they are). Read with
`cJSON_GetObjectItem`, `cJSON_GetArrayItem`, `cJSON_GetArraySize` and `cJSON_ArrayForEach`;
numbers have `valueint` (an `int`) and `valuedouble`, Booleans are `cJSON_IsTrue`, strings
`valuestring`. A missing key gives `NULL`. Extra keys (`name`, `note`) can be ignored.

## Outputs

Add one item to `outputs` per declared output name, with no other names. Each leaf is a **number
holding a term handle** (`term_t`) of an integer or Boolean term, nested in cJSON arrays to the
declared shape: `cJSON_AddNumberToObject(outputs, "k", k)` for a scalar,
`cJSON_AddItemToObject(outputs, "x", cJSON_CreateIntArray(x, n))` for a 1-D array of terms, and
`cJSON_CreateArray` with `cJSON_AddItemToArray` for deeper shapes. At each solution the driver
replaces every leaf by its value in the model: integers exactly, read through GMP (no 32- or 64-bit
limit), Booleans as `true`/`false`. A leaf may be any integer or Boolean term, a compound one
(a sum) or a constant (`yices_int32(5)`) included.

A leaf that is not a number, not a term handle, or a term of another type (real, bit-vector) is
`error` naming the output; no outputs at all is `error` ("create_model declared no outputs").

## Objective

None. This integration takes no objective: a satisfaction problem declares none, and an
optimisation problem is out of scope. There is no objective call to make; the old driver's
`dcp_minimize`/`dcp_maximize` no longer exist, and calling them is a `compilation_error` (an
implicit function declaration is an error here). Incumbents: none, as nothing is optimised.

## Solving

The runner forces nothing on the context but its time budget: no parameters, no assumptions.

- After `create_model` returns, a Yices error left in its error report (`yices_error_code()`), from
  a builder or an assertion whose failure the submission did not handle, is `error` "Yices
  reported an error while create_model ran: <the last Yices message>". A `NULL` context is `error`.
- The driver checks the context (`yices_check_context`). SAT gives a solution; the driver then
  asserts a no-good over the declared output leaves only (an integer leaf differs from its value,
  a Boolean leaf is negated) and checks again, so solutions are distinct on the declared outputs
  and auxiliary terms do not repeat one. A solution identical to an earlier one is not printed.
  `yices_assert_blocking_clause` is not used.
- Status: `limit` when `solution_limit` solutions were printed, `complete` when a check is UNSAT
  after at least one solution, `unsat` when the first check is UNSAT, `timeout` when the deadline
  interrupted a check (or Yices returned UNKNOWN at the deadline). UNKNOWN before the deadline, or
  a failed check, is `error` with Yices's message.
- Time: the driver's deadline is `execution_timeout - 0.3 s` (at least 0.1 s) after the binary
  starts, so `create_model` counts. Each check arms `setitimer(ITIMER_REAL)` for the time left and
  the `SIGALRM` handler calls `yices_stop_search`. A submission must not use `SIGALRM`, `alarm` or
  `setitimer`. `run.py` kills a binary still running at `execution_timeout` (a slow
  `create_model`) and reports `timeout` "C execution exceeded limit".
- A crash (a signal, a nonzero `exit`) before a status is `error` "C process killed by signal
  SIGSEGV" or "C process exited with code N before reporting a status", with the tail of stderr.
- The status record carries `solve_seconds`, and for benchmarking `read_seconds`,
  `build_seconds` (`create_model`) and `main_seconds`, all from the binary's start on the
  monotonic clock. The evaluator maps `timeout` to `execution_timeout`, `unsat` to
  `no_solution` and `error` to `execution_error`.

## Compilation

Yes. [run.py](run.py) runs one command under the `compilation_timeout` budget (default 120 s):
`gcc -std=gnu11 -O2 -DDCP_ROSETTA -include /opt/c/dcp.h -Werror=implicit-function-declaration
-I/opt/c -I/opt/yices/include /input/model.c /opt/c/driver.o -L/opt/yices/lib -lyices -lcjson
-lgmp -lm -o /tmp/candidate` (`COMPILE` in run.py).

A compile or link error (a missing `create_model`, another signature, a `main` outside
`#ifndef DCP_ROSETTA`) is `compilation_error` "C compilation failed: " followed by the last 3000
characters of gcc's stderr (with a leading `...` when cut). Running past the budget is
`compilation_error` "Compilation timed out". Warnings go to stderr and do not fail the build.

## Environment

Image `dcp-eval/yices_c:v1` ([Dockerfile](Dockerfile)), on `python:3.12.11-slim-bookworm` (pinned
by digest), Debian packages from the snapshot archive at a fixed time:

- Yices 2.7.0 with MCSAT (`yices_has_mcsat()` is true), built from the `yices-2.7.0` tag (commit
  `85cf17e44eac76b5d14b297c09fc9bfecf47ef65`) with libpoly 0.2.1 (commit `3d5e6fbd`) and CUDD
  3.0.0 (commit `f54f5333`), installed in `/opt/yices` (headers in `/opt/yices/include`,
  libraries in `/opt/yices/lib`, known to the loader through `ldconfig`; `C_INCLUDE_PATH` and
  `LIBRARY_PATH` point there). GPL-3.0; no key, size limit or registration.
- gcc 12.2 (`cc`), GMP 6.2.1, cJSON 1.7.15 (`<cjson/cJSON.h>`, `-lcjson`) as the JSON library.
  The driver is prebuilt as `/opt/c/driver.o`, its header is `/opt/c/dcp.h`.
- Python 3.12.11 runs only the runner (`/opt/runner/run.py` with `runtime.py`); it is not in the
  solve path.
- The evaluator runs the container with no network, a read-only root file system, user 65534,
  all capabilities dropped, `/input` read-only with only `model.c` and `request.json`, and a
  512 MiB writable `/tmp` (where the candidate is built).

## Traps

- **A plain number leaf is read as a term handle**, not as a value: `cJSON_AddNumberToObject(outputs,
  "k", 5)` reports the value of whatever term has handle 5. A constant output is `yices_int32(5)`.
- **The context must stay assertable**: the driver asserts its no-goods into the returned context,
  so do not create it in `one-shot` mode, and do not leave it interrupted.
- **Errors are read from Yices's error report** after `create_model`: a failed call is an `error`
  even when the model goes on and ignores it, and the message is that of the last failure. A
  submission that probes a call it expects to fail calls `yices_clear_error()` after it.
- **Log to stderr.** The driver points the process's stdout at stderr before `create_model`, so
  `printf` and `yices_pp_term(stdout, ...)` reach the log, never the protocol.
- **No `exit`, `abort` or `main`** outside the run block: the run counts as reported only when the
  driver exits with its own status code.

## Skeleton

The frame of a submission; the model goes where the comment says. A complete submission is the pilot fixture
[tests/fixtures/model_yices_c.c](../../../tests/fixtures/model_yices_c.c).

```c
#include <yices.h>
#include <cjson/cJSON.h>

/* <What the problem is.> */
context_t *create_model(const cJSON *instance, cJSON *outputs) {
  int n = cJSON_GetObjectItem(instance, "n")->valueint;  /* <what the field holds> */
  term_t x[n];  /* <the declared output> */
  for (int i = 0; i < n; i++) x[i] = yices_new_uninterpreted_term(yices_int_type());
  context_t *ctx = yices_new_context(NULL);
  /* ... the model: constraints with yices_assert_formula(ctx, ...) */
  cJSON_AddItemToObject(outputs, "x", cJSON_CreateIntArray(x, n));
  return ctx;
}
```

## Standalone run

The header (the first lines of the file) and the run block (the last):

```c
/* <problem>: a Yices (C) model from DCP Rosetta.
 * Download the `<problem>.json` instances from the model's page:
 *   https://dcp-bench.github.io/DCP-Rosetta/problems/<problem>.html
 * Then build it (after installing Yices 2 from https://github.com/SRI-CSL/yices2, and cJSON:
 * `apt install libcjson-dev`) and run it on the first instance:
 *   cc <problem>.c -o <problem> -lyices -lcjson && ./<problem> <problem>.json
 */
```

```c
#ifndef DCP_ROSETTA
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
  static char text[1 << 24];  /* the instance file */
  fread(text, 1, sizeof text - 1, fopen(argv[1], "rb"));
  cJSON *instance = cJSON_GetArrayItem(cJSON_Parse(text), argc > 2 ? atoi(argv[2]) : 0);
  yices_init();
  cJSON *outputs = cJSON_CreateObject();
  context_t *ctx = create_model(instance, outputs);
  if (yices_check_context(ctx, NULL) == YICES_STATUS_SAT) {
    model_t *model = yices_get_model(ctx, 1);
    cJSON *leaf;
    printf("x =");
    cJSON_ArrayForEach(leaf, cJSON_GetObjectItem(outputs, "x")) {
      int64_t value;
      yices_get_int64_value(model, leaf->valueint, &value);
      printf(" %" PRId64, value);
    }
    printf("\n");
  } else {
    printf("No solution\n");
  }
  return 0;
}
#endif
```

Every model carries this header and run block, with `<problem>` replaced by the problem
id, so a reader can build and run it with Yices 2 and cJSON: the header as the first lines, the run
block (under `#ifndef DCP_ROSETTA`) as the last, the model between them. The runner compiles with
`-DDCP_ROSETTA`, so the block is never compiled during evaluation. The block prints each declared
output in the form it has: a scalar with one `yices_get_int64_value` (or `yices_get_bool_value`
for a Boolean term, an `int32_t`), an array leaf by leaf with `cJSON_ArrayForEach`, nested once
more per dimension.

A problem whose instance file is empty (`bench/dataset/<problem>/<problem>.json` is `[]`) has all
its data fixed by the statement. Its header names no instance file:

```c
/* abbots_puzzle: a Yices (C) model from DCP Rosetta.
 *   https://dcp-bench.github.io/DCP-Rosetta/problems/abbots_puzzle.html
 * Build and run it (after installing Yices 2 from https://github.com/SRI-CSL/yices2, and cJSON:
 * `apt install libcjson-dev`) with:
 *   cc abbots_puzzle.c -o abbots_puzzle -lyices -lcjson && ./abbots_puzzle
 */
```

and its run block is `int main(void)`, without the file reading, calling
`create_model(cJSON_CreateObject(), outputs)`.
