"""Readiness checks for the yices_c integration and its current image.

Drives the repository evaluator against real containers, prints a JSON object
mapping check name to Boolean on stdout, and exits nonzero if any check failed.
`python -m generation.readiness check --solver yices_c` runs this and keeps
its output as the readiness evidence.

Every submission is one C file that includes <yices.h> and <cjson/cJSON.h> and defines
`context_t *create_model(const cJSON *instance, cJSON *outputs)`. The image compiles it
against the driver. The integration is satisfaction-only ("optimization": false):
`unsupported_optimization` hands an optimisation reference a model that can only be satisfied,
and the evaluator must reject its non-optimal answer; `objective_refused` checks that the
objective API of the old driver (dcp_minimize) is gone and fails at compile time.
`standalone_block` and `standalone_run` check the run block: left out by the runner, and
compiling and running with the header's command.
"""
import json
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from evaluation import evaluate
from evaluation.execution import image_identity
from evaluation.results import EvaluationError

SOLVER = "yices_c"

# A tiny trusted reference, kept here so this script does not depend on the
# test suite. n=2 gives x+y==2 exactly three solutions.
REFERENCE = '''
# Data
n = 2
optimize = False
# End of data
import cpmpy as cp
import json
x = cp.intvar(0, n, name="x")
y = cp.intvar(0, n, name="y")
model = cp.Model(x + y >= n if optimize else x + y == n)
if optimize:
    model.minimize(x + y)
model.solve()
solution = {"x": int(x.value()), "y": int(y.value())}
print(json.dumps(solution))
'''
OPTIMIZING = REFERENCE.replace("optimize = False", "optimize = True")
FLAG_REFERENCE = REFERENCE.replace(
    'solution = {"x": int(x.value()), "y": int(y.value())}',
    'solution = {"x": int(x.value()), "y": int(y.value()), "flag": bool(x.value() == 0)}')
CONSTANT_REFERENCE = REFERENCE.replace(
    'solution = {"x": int(x.value()), "y": int(y.value())}',
    'solution = {"x": int(x.value()), "y": int(y.value()), "k": 5}')
NESTED_REFERENCE = REFERENCE.replace(
    'solution = {"x": int(x.value()), "y": int(y.value())}',
    'solution = {"x": int(x.value()), "y": int(y.value()), '
    '"cube": [[[int(x.value()), int(y.value())], [int(y.value()), int(x.value())]]], '
    '"flags": [[bool(x.value() == 0), bool(y.value() == 0)]], '
    '"big": 30000000000 + 10 * int(x.value()) + int(y.value())}')
SHAPED_REF = """
# Data
n = 2
rows = [[1], [2, 3]]
mixed = [[1, "a"], [2, "b"]]
label = "first"
# End of data
import cpmpy as cp
import json
total = cp.intvar(0, 1000, name="total")
key = cp.intvar(0, 1000, name="key")
model = cp.Model(total == n + sum(sum(row) for row in rows), key == sum(row[0] for row in mixed))
model.solve()
solution = {"total": int(total.value()), "key": int(key.value())}
print(json.dumps(solution))
"""
SHAPES_REF = """
# Data
n = 2
# End of data
import cpmpy as cp
import json
cube = cp.intvar(0, 10, shape=(2, 2, 2), name="cube")
grid = cp.boolvar(shape=(2, 2), name="grid")
big = cp.intvar(0, 40000000000, name="big")
model = cp.Model([cube[i, j, k] == i + j + k + n for i in range(2) for j in range(2) for k in range(2)],
                 [grid[i, j] == (i == j) for i in range(2) for j in range(2)],
                 big == 30000000000 + n)
model.solve()
solution = {"cube": cube.value().tolist(), "grid": grid.value().tolist(), "big": int(big.value())}
print(json.dumps(solution))
"""
LARGE_REF = """
# Data
n = 1500
# End of data
import cpmpy as cp
import json
b = cp.boolvar(shape=3000, name="b")
count = cp.intvar(0, 3000, name="count")
model = cp.Model(count == cp.sum(b), count == n)
model.solve()
solution = {"b": b.value().tolist(), "count": int(count.value())}
print(json.dumps(solution))
"""
NONLINEAR_REF = """
# Data
n = 2
# End of data
import cpmpy as cp
import json
x = cp.intvar(1, 20, name="x")
y = cp.intvar(1, 20, name="y")
model = cp.Model(x * y == 6 * n, x < y)
model.solve()
solution = {"x": int(x.value()), "y": int(y.value())}
print(json.dumps(solution))
"""

# Shared by the models below: the context and a bounded integer variable asserted into it.
PRELUDE = '''#include <yices.h>
#include <cjson/cJSON.h>

static context_t *ctx;

static term_t var(int lo, int hi) {
  term_t v = yices_new_uninterpreted_term(yices_int_type());
  yices_assert_formula(ctx, yices_arith_geq_atom(v, yices_int32(lo)));
  yices_assert_formula(ctx, yices_arith_leq_atom(v, yices_int32(hi)));
  return v;
}
'''

GOOD = PRELUDE + '''
context_t *create_model(const cJSON *instance, cJSON *outputs) {
  int n = cJSON_GetObjectItem(instance, "n")->valueint;
  ctx = yices_new_context(NULL);
  term_t x = var(0, n), y = var(0, n);
  yices_assert_formula(ctx, yices_arith_eq_atom(yices_add(x, y), yices_int32(n)));
  cJSON_AddNumberToObject(outputs, "x", x);
  cJSON_AddNumberToObject(outputs, "y", y);
  return ctx;
}
'''
# unsupported_optimization: x + y == n + 1 satisfies the constraint x + y >= n of the minimising
# reference, but is not optimal (the optimum is n): the evaluator must reject it.
NOT_OPTIMAL = GOOD.replace("var(0, n), y = var(0, n)", "var(0, n + 1), y = var(0, n + 1)").replace(
    "yices_int32(n)));", "yices_int32(n + 1)));")
# objective_refused: the old driver's objective call no longer exists.
WITH_OBJECTIVE = GOOD.replace("  cJSON_AddNumberToObject(outputs, \"x\", x);",
                              "  dcp_minimize(yices_add(x, y));\n  cJSON_AddNumberToObject(outputs, \"x\", x);")
BOOL_OUTPUT = PRELUDE + '''
/* flag is true exactly when x == 0. */
context_t *create_model(const cJSON *instance, cJSON *outputs) {
  int n = cJSON_GetObjectItem(instance, "n")->valueint;
  ctx = yices_new_context(NULL);
  term_t x = var(0, n), y = var(0, n);
  yices_assert_formula(ctx, yices_arith_eq_atom(yices_add(x, y), yices_int32(n)));
  term_t flag = yices_new_uninterpreted_term(yices_bool_type());
  yices_assert_formula(ctx, yices_iff(flag, yices_arith_eq_atom(x, yices_int32(0))));
  cJSON_AddNumberToObject(outputs, "x", x);
  cJSON_AddNumberToObject(outputs, "y", y);
  cJSON_AddNumberToObject(outputs, "flag", flag);
  return ctx;
}
'''
CONSTANT_OUTPUT = GOOD.replace('  cJSON_AddNumberToObject(outputs, "y", y);\n',
                               '  cJSON_AddNumberToObject(outputs, "y", y);\n'
                               '  cJSON_AddNumberToObject(outputs, "k", yices_int32(5));\n')
NESTED = PRELUDE + '''
context_t *create_model(const cJSON *instance, cJSON *outputs) {
  int n = cJSON_GetObjectItem(instance, "n")->valueint;
  ctx = yices_new_context(NULL);
  term_t x = var(0, n), y = var(0, n);
  yices_assert_formula(ctx, yices_arith_eq_atom(yices_add(x, y), yices_int32(n)));
  term_t fx = yices_new_uninterpreted_term(yices_bool_type());
  term_t fy = yices_new_uninterpreted_term(yices_bool_type());
  yices_assert_formula(ctx, yices_iff(fx, yices_arith_eq_atom(x, yices_int32(0))));
  yices_assert_formula(ctx, yices_iff(fy, yices_arith_eq_atom(y, yices_int32(0))));
  term_t pair1[2] = {x, y}, pair2[2] = {y, x}, row[2] = {fx, fy};
  cJSON *cube = cJSON_CreateArray(), *plane = cJSON_CreateArray(), *flags = cJSON_CreateArray();
  cJSON_AddItemToArray(plane, cJSON_CreateIntArray(pair1, 2));
  cJSON_AddItemToArray(plane, cJSON_CreateIntArray(pair2, 2));
  cJSON_AddItemToArray(cube, plane);
  cJSON_AddItemToArray(flags, cJSON_CreateIntArray(row, 2));
  cJSON_AddNumberToObject(outputs, "x", x);
  cJSON_AddNumberToObject(outputs, "y", y);
  cJSON_AddItemToObject(outputs, "cube", cube);
  cJSON_AddItemToObject(outputs, "flags", flags);
  cJSON_AddNumberToObject(outputs, "big",
      yices_add(yices_int64(30000000000LL), yices_add(yices_mul(yices_int32(10), x), y)));
  return ctx;
}
'''
SHAPED = '''#include <yices.h>
#include <cjson/cJSON.h>

/* Reads the ragged and mixed fields from the JSON instance; label, name and note are ignored. */
context_t *create_model(const cJSON *instance, cJSON *outputs) {
  long long total = cJSON_GetObjectItem(instance, "n")->valueint, key = 0;
  const cJSON *row, *item;
  cJSON_ArrayForEach(row, cJSON_GetObjectItem(instance, "rows"))
    cJSON_ArrayForEach(item, row) total += item->valueint;
  cJSON_ArrayForEach(row, cJSON_GetObjectItem(instance, "mixed")) key += cJSON_GetArrayItem(row, 0)->valueint;
  cJSON_AddNumberToObject(outputs, "total", yices_int64(total));
  cJSON_AddNumberToObject(outputs, "key", yices_int64(key));
  return yices_new_context(NULL);
}
'''
# error_detail: Yices itself rejects the model (a product of variables in the default context);
# the submission ignores the failed assertion's return value, as plain Yices code may.
FAILING = PRELUDE + '''
context_t *create_model(const cJSON *instance, cJSON *outputs) {
  int n = cJSON_GetObjectItem(instance, "n")->valueint;
  ctx = yices_new_context(NULL);
  term_t x = var(0, n), y = var(0, n);
  yices_assert_formula(ctx, yices_arith_eq_atom(yices_mul(x, y), yices_int32(1)));
  cJSON_AddNumberToObject(outputs, "x", x);
  return ctx;
}
'''
# The same product is fine in a context made for the nonlinear logic.
NONLINEAR = PRELUDE + '''
context_t *create_model(const cJSON *instance, cJSON *outputs) {
  int n = cJSON_GetObjectItem(instance, "n")->valueint;
  ctx_config_t *config = yices_new_config();
  yices_default_config_for_logic(config, "QF_NIA");
  ctx = yices_new_context(config);
  yices_free_config(config);
  term_t x = var(1, 20), y = var(1, 20);
  yices_assert_formula(ctx, yices_arith_eq_atom(yices_mul(x, y), yices_int32(6 * n)));
  yices_assert_formula(ctx, yices_arith_lt_atom(x, y));
  cJSON_AddNumberToObject(outputs, "x", x);
  cJSON_AddNumberToObject(outputs, "y", y);
  return ctx;
}
'''
# A type error in a builder: yices_add of an integer and a Boolean returns NULL_TERM, passed on.
BAD_TERM = PRELUDE + '''
context_t *create_model(const cJSON *instance, cJSON *outputs) {
  int n = cJSON_GetObjectItem(instance, "n")->valueint;
  ctx = yices_new_context(NULL);
  term_t x = var(0, n);
  term_t bad = yices_add(x, yices_true());
  yices_assert_formula(ctx, yices_arith_geq_atom(bad, yices_int32(0)));
  cJSON_AddNumberToObject(outputs, "x", x);
  return ctx;
}
'''
SEGFAULT = '''#include <yices.h>
#include <cjson/cJSON.h>

context_t *create_model(const cJSON *instance, cJSON *outputs) {
  volatile int *p = 0;
  *p = 1;
  return 0;
}
'''
# stray_stdout: the model prints with printf and with Yices's own printer.
CHATTY = PRELUDE + '''
#include <stdio.h>
context_t *create_model(const cJSON *instance, cJSON *outputs) {
  printf("building the model\\n");
  int n = cJSON_GetObjectItem(instance, "n")->valueint;
  ctx = yices_new_context(NULL);
  term_t x = var(0, n), y = var(0, n);
  yices_pp_term(stdout, yices_add(x, y), 80, 1, 0);
  fflush(stdout);
  yices_assert_formula(ctx, yices_arith_eq_atom(yices_add(x, y), yices_int32(n)));
  cJSON_AddNumberToObject(outputs, "x", x);
  cJSON_AddNumberToObject(outputs, "y", y);
  return ctx;
}
'''
# auxiliary_free_distinct: a free auxiliary term outside the outputs must not repeat solutions.
AUXILIARY = GOOD.replace('  cJSON_AddNumberToObject(outputs, "x"',
                         '  (void)var(0, 5); /* spare, not an output */\n  cJSON_AddNumberToObject(outputs, "x"')
SHAPES = PRELUDE + '''
context_t *create_model(const cJSON *instance, cJSON *outputs) {
  int n = cJSON_GetObjectItem(instance, "n")->valueint;
  ctx = yices_new_context(NULL);
  cJSON *cube = cJSON_CreateArray(), *grid = cJSON_CreateArray();
  for (int i = 0; i < 2; i++) {
    cJSON *plane = cJSON_CreateArray(), *line = cJSON_CreateArray();
    for (int j = 0; j < 2; j++) {
      cJSON *cells = cJSON_CreateArray();
      for (int k = 0; k < 2; k++) {
        term_t c = var(0, 10);
        yices_assert_formula(ctx, yices_arith_eq_atom(c, yices_int32(i + j + k + n)));
        cJSON_AddItemToArray(cells, cJSON_CreateNumber(c));
      }
      cJSON_AddItemToArray(plane, cells);
      term_t g = yices_new_uninterpreted_term(yices_bool_type());
      yices_assert_formula(ctx, i == j ? g : yices_not(g));
      cJSON_AddItemToArray(line, cJSON_CreateNumber(g));
    }
    cJSON_AddItemToArray(cube, plane);
    cJSON_AddItemToArray(grid, line);
  }
  term_t big = yices_new_uninterpreted_term(yices_int_type());
  yices_assert_formula(ctx, yices_arith_eq_atom(big, yices_int64(30000000000LL + n)));
  cJSON_AddItemToObject(outputs, "cube", cube);
  cJSON_AddItemToObject(outputs, "grid", grid);
  cJSON_AddNumberToObject(outputs, "big", big);
  return ctx;
}
'''
LARGE = PRELUDE + '''
context_t *create_model(const cJSON *instance, cJSON *outputs) {
  int n = cJSON_GetObjectItem(instance, "n")->valueint;
  ctx = yices_new_context(NULL);
  enum { N = 3000 };
  static term_t b[N], ones[N];
  for (int i = 0; i < N; i++) {
    b[i] = yices_new_uninterpreted_term(yices_bool_type());
    ones[i] = yices_ite(b[i], yices_int32(1), yices_int32(0));
  }
  term_t total = yices_sum(N, ones);
  yices_assert_formula(ctx, yices_arith_eq_atom(total, yices_int32(n)));
  cJSON_AddItemToObject(outputs, "b", cJSON_CreateIntArray(b, N));
  cJSON_AddNumberToObject(outputs, "count", total);
  return ctx;
}
'''
# timeout_cleanup: an optimal Golomb ruler of 11 marks within length 71 takes far longer than
# the 3 s budget to find or refute.
SLOW = PRELUDE + '''
#define MARKS 11
context_t *create_model(const cJSON *instance, cJSON *outputs) {
  int n = cJSON_GetObjectItem(instance, "n")->valueint;
  ctx = yices_new_context(NULL);
  term_t m[MARKS], d[MARKS * MARKS];
  int count = 0;
  for (int i = 0; i < MARKS; i++) m[i] = var(0, 71);
  yices_assert_formula(ctx, yices_arith_eq_atom(m[0], yices_int32(0)));
  for (int i = 0; i + 1 < MARKS; i++) yices_assert_formula(ctx, yices_arith_lt_atom(m[i], m[i + 1]));
  for (int i = 0; i < MARKS; i++)
    for (int j = i + 1; j < MARKS; j++) d[count++] = yices_sub(m[j], m[i]);
  yices_assert_formula(ctx, yices_distinct(count, d));
  term_t y = var(n, n);
  cJSON_AddNumberToObject(outputs, "y", y);
  return ctx;
}
'''
UNCOMPILABLE = "this is not C\n"
MALFORMED = PRELUDE + '''
context_t *create_model(const cJSON *instance, cJSON *outputs) {
  int n = cJSON_GetObjectItem(instance, "n")->valueint;
  ctx = yices_new_context(NULL);
  (void)var(0, n);
  return ctx;
}
'''
UNSATISFIABLE = PRELUDE + '''
context_t *create_model(const cJSON *instance, cJSON *outputs) {
  ctx = yices_new_context(NULL);
  term_t x = var(0, 5);
  yices_assert_formula(ctx, yices_arith_eq_atom(x, yices_int32(0)));
  yices_assert_formula(ctx, yices_arith_eq_atom(x, yices_int32(1)));
  cJSON_AddNumberToObject(outputs, "x", x);
  return ctx;
}
'''
# isolation: the model probes the container from inside create_model; a failed probe exits
# nonzero with its reason on stderr.
ISOLATED = '''#include <arpa/inet.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <unistd.h>
#include <yices.h>
#include <cjson/cJSON.h>

static void refuse(const char *why) {
  fprintf(stderr, "isolation: %s\\n", why);
  exit(3);
}

static int reachable(void) {
  int fd = socket(AF_INET, SOCK_STREAM, 0);
  if (fd < 0) return 0;
  fcntl(fd, F_SETFL, O_NONBLOCK);
  struct sockaddr_in address;
  memset(&address, 0, sizeof address);
  address.sin_family = AF_INET;
  address.sin_port = htons(443);
  inet_pton(AF_INET, "1.1.1.1", &address.sin_addr);
  if (connect(fd, (struct sockaddr *)&address, sizeof address) == 0) { close(fd); return 1; }
  if (errno != EINPROGRESS) { close(fd); return 0; }
  struct pollfd waiting = {fd, POLLOUT, 0};
  int error = 0;
  socklen_t length = sizeof error;
  int ready = poll(&waiting, 1, 500) > 0;
  if (ready) getsockopt(fd, SOL_SOCKET, SO_ERROR, &error, &length);
  close(fd);
  return ready && error == 0;
}

static void probe(void) {
  struct stat st;
  if (getuid() == 0) refuse("container runs as root");
  if (stat("/dataset", &st) == 0) refuse("dataset is visible to the candidate");
  DIR *dir = opendir("/input");
  int entries = 0, model = 0, request = 0;
  for (struct dirent *e; dir && (e = readdir(dir));) {
    if (!strcmp(e->d_name, ".") || !strcmp(e->d_name, "..")) continue;
    entries++;
    model += !strcmp(e->d_name, "model.c");
    request += !strcmp(e->d_name, "request.json");
  }
  if (entries != 2 || !model || !request) refuse("unexpected /input");
  FILE *written = fopen("/input/written", "w");
  if (written) refuse("input is writable");
  if (reachable()) refuse("network reachable");
}

context_t *create_model(const cJSON *instance, cJSON *outputs) {
  probe();
  int n = cJSON_GetObjectItem(instance, "n")->valueint;
  term_t x = yices_new_uninterpreted_term(yices_int_type());
  term_t y = yices_new_uninterpreted_term(yices_int_type());
  context_t *ctx = yices_new_context(NULL);
  yices_assert_formula(ctx, yices_arith_geq_atom(x, yices_int32(0)));
  yices_assert_formula(ctx, yices_arith_geq_atom(y, yices_int32(0)));
  yices_assert_formula(ctx, yices_arith_eq_atom(yices_add(x, y), yices_int32(n)));
  cJSON_AddNumberToObject(outputs, "x", x);
  cJSON_AddNumberToObject(outputs, "y", y);
  return ctx;
}
'''
# The pilot fixture: a header, the model, and a standalone run block under #ifndef DCP_ROSETTA,
# which the runner leaves out (it would define a second main and read a file named on the
# command line).
STANDALONE = (Path(__file__).resolve().parents[3] / "tests/fixtures/model_yices_c.c").read_text(encoding="utf-8")
# standalone_run: the same file, whose create_model (only as compiled by the runner) first builds
# the file itself with the header's command, without DCP_ROSETTA, runs it on an instance file
# and checks what it prints; any failure exits nonzero with the reason on stderr.
SELF_TEST = '''
#ifdef DCP_ROSETTA
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static void standalone_run(int n) {
  FILE *instances = fopen("/tmp/instances.json", "w");
  fprintf(instances, "[{\\"n\\": %d}]", n);
  fclose(instances);
  if (system("cc /input/model.c -o /tmp/standalone -lyices -lcjson 1>&2 "
             "&& /tmp/standalone /tmp/instances.json > /tmp/standalone.out")) {
    fprintf(stderr, "standalone: the header's command failed\\n");
    exit(3);
  }
  char printed[256] = {0};
  FILE *out = fopen("/tmp/standalone.out", "r");
  fread(printed, 1, sizeof printed - 1, out);
  fclose(out);
  fprintf(stderr, "standalone printed: %s", printed);
  int x, y;
  if (sscanf(printed, "x = %d\\ny = %d", &x, &y) != 2 || x + y != n || x < 0 || y < 0) {
    fprintf(stderr, "standalone: unexpected output\\n");
    exit(3);
  }
}
#endif
'''
STANDALONE_RUN = STANDALONE.replace(
    "context_t *create_model(const cJSON *instance, cJSON *outputs) {\n",
    SELF_TEST + "\ncontext_t *create_model(const cJSON *instance, cJSON *outputs) {\n", 1).replace(
    "  int n = cJSON_GetObjectItem(instance, \"n\")->valueint;  /* the sum */\n",
    "  int n = cJSON_GetObjectItem(instance, \"n\")->valueint;  /* the sum */\n"
    "#ifdef DCP_ROSETTA\n  standalone_run(n);\n#endif\n", 1)
SHAPED_INSTANCE = {"n": 3, "rows": [[4, 5, 6], [], [1]], "mixed": [[3, "c"]], "label": "second",
                   "name": "readiness", "note": "ragged rows, mixed rows, an unused string"}


def main():
    assert "standalone_run(n);" in STANDALONE_RUN and "static void standalone_run" in STANDALONE_RUN
    results = {}
    with tempfile.TemporaryDirectory(prefix="dcp_readiness_") as directory:
        temp = Path(directory)

        def candidate(name, source):
            path = temp / f"{name}.c"
            path.write_text(source, encoding="utf-8")
            return path

        def check(name, source, reference=REFERENCE, expected=None, **kwargs):
            result = evaluate(candidate(name, source), "readiness", SOLVER,
                              reference_source=reference, **kwargs)
            results[name] = result["accepted"] if expected is None else (
                not result["accepted"] and result["reason"] in expected)
            return result

        check("satisfaction", GOOD)
        check("changed_instances", GOOD, instances=[{"n": 3, "optimize": False}], instance_count=2)
        # Every solution of a small satisfaction problem, exactly once: accepted with a limit of
        # 10 and 3 solutions, so the search was exhausted and no output repeats.
        result = check("enumeration", GOOD, solution_limit=10)
        results["enumeration"] = result["accepted"] and result["solutions_checked"] == 3
        check("unsupported_optimization", NOT_OPTIMAL, reference=OPTIMIZING,
              expected={"suboptimal_solution", "invalid_solution", "wrong_solution"})
        result = check("objective_refused", WITH_OBJECTIVE, reference=OPTIMIZING,
                       expected={"compilation_error"})
        results["objective_refused"] = results["objective_refused"] and "dcp_minimize" in json.dumps(result)
        check("bool_output", BOOL_OUTPUT, reference=FLAG_REFERENCE, solution_limit=2)
        check("constant_output", CONSTANT_OUTPUT, reference=CONSTANT_REFERENCE)
        check("nested_outputs", NESTED, reference=NESTED_REFERENCE, solution_limit=3)
        check("isolation", ISOLATED)
        check("nonlinear_logic", NONLINEAR, reference=NONLINEAR_REF, solution_limit=3)
        check("malformed_output", MALFORMED, expected={"execution_error", "invalid_output"})
        check("empty_output", UNSATISFIABLE, expected={"no_solution"})
        check("compilation_error", UNCOMPILABLE, expected={"compilation_error"})
        # The stop must land within a margin of the budget, not merely be reported.
        started = time.monotonic()
        check("timeout_cleanup", SLOW, expected={"execution_timeout"}, execution_timeout=3)
        results["timeout_cleanup"] = results["timeout_cleanup"] and time.monotonic() - started < 40
        result = check("standalone_block", STANDALONE, solution_limit=3)
        results["standalone_block"] = result["accepted"] and result["solutions_checked"] == 3
        check("standalone_run", STANDALONE_RUN)

        # Bug-class checks (readiness level 2).
        check("output_shapes", SHAPES, reference=SHAPES_REF)
        check("instance_shapes", SHAPED, reference=SHAPED_REF, instances=[SHAPED_INSTANCE], instance_count=2)
        result = evaluate(candidate("error_detail", FAILING), "readiness", SOLVER, reference_source=REFERENCE)
        results["error_detail"] = (result["reason"] == "execution_error"
                                   and "does not support non-linear arithmetic" in json.dumps(result))
        result = evaluate(candidate("bad_term", BAD_TERM), "readiness", SOLVER, reference_source=REFERENCE)
        results["error_detail_builder"] = (result["reason"] == "execution_error"
                                           and "Yices reported an error" in json.dumps(result))
        result = evaluate(candidate("segfault", SEGFAULT), "readiness", SOLVER, reference_source=REFERENCE)
        results["crash_detail"] = (result["reason"] == "execution_error" and "SIGSEGV" in json.dumps(result))
        check("stray_stdout", CHATTY)
        result = check("auxiliary_free_distinct", AUXILIARY, solution_limit=10)
        results["auxiliary_free_distinct"] = result["accepted"] and result["solutions_checked"] == 3
        check("large_model", LARGE, reference=LARGE_REF, execution_timeout=120, reference_timeout=120)

    try:
        image_identity({"id": SOLVER, "image": "dcp-eval/definitely-absent:readiness"})
        results["missing_image"] = False
    except EvaluationError as error:
        results["missing_image"] = error.reason == "infrastructure_error"

    print(json.dumps(results, sort_keys=True))
    if not all(results.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
