/* Driver for Yices submissions in C (satisfaction only).
 *
 * The submission's create_model(instance, outputs) builds a Yices context holding the model,
 * declares its outputs as a cJSON tree of term handles, and returns the context. This driver
 * owns main() and yices_init(), checks the context within the time budget, enumerates solutions
 * with no-goods over the declared outputs, and writes the runner protocol: one "solution" record
 * per solution, then one "status" record. The protocol goes to a private copy of stdout; the
 * process's own stdout is pointed at stderr, so nothing the submission or Yices prints can reach
 * the protocol.
 *
 * Yices 2 has no optimiser, and this integration takes no objective (metadata.json
 * "optimization": false): a submission declares a satisfaction model only.
 *
 * The status record carries, besides solve_seconds, the phases of the run for benchmarking, all
 * on the monotonic (steady) clock from main's start: read_seconds until the request was read,
 * build_seconds for create_model (the model is in the context when it returns), and main_seconds
 * until the status. */
#define _GNU_SOURCE
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>

#include "dcp.h"

/* Exit code meaning "a status record was written"; run.py treats any other exit as a crash. */
#define STATUS_WRITTEN 79

static FILE *protocol;
static double t0, deadline, read_seconds, build_seconds;

static double now(void) {
  struct timespec ts;
  clock_gettime(CLOCK_MONOTONIC, &ts);
  return ts.tv_sec + ts.tv_nsec * 1e-9;
}

static void record(cJSON *rec) {
  char *text = cJSON_PrintUnformatted(rec);
  fputs(text, protocol);
  fputc('\n', protocol);
  fflush(protocol);
  free(text);
  cJSON_Delete(rec);
}

__attribute__((noreturn)) static void finish(const char *status, const char *detail) {
  double seconds = now() - t0;
  cJSON *rec = cJSON_CreateObject();
  cJSON_AddStringToObject(rec, "type", "status");
  cJSON_AddStringToObject(rec, "status", status);
  cJSON_AddNumberToObject(rec, "solve_seconds", seconds);
  cJSON_AddNumberToObject(rec, "build_seconds", build_seconds);
  cJSON_AddNumberToObject(rec, "read_seconds", read_seconds);
  cJSON_AddNumberToObject(rec, "main_seconds", seconds);
  cJSON_AddStringToObject(rec, "detail", detail ? detail : "");
  record(rec);
  exit(STATUS_WRITTEN);
}

__attribute__((noreturn, format(printf, 1, 2))) static void fail(const char *format, ...) {
  char message[4096];
  va_list args;
  va_start(args, format);
  vsnprintf(message, sizeof message, format, args);
  va_end(args);
  finish("error", message);
}

/* "<what>: <the last Yices error>". */
__attribute__((noreturn)) static void yices_fail(const char *what) {
  char *text = yices_error_string();
  fail("%s: %s", what, text ? text : "unknown Yices error");
}

/* ---- the declared outputs: leaves in tree order ---- */
static cJSON *outputs;
static term_t *leaves;
static int *leaf_is_bool;
static size_t n_leaves, cap_leaves;

static void collect(const char *name, const cJSON *node) {
  if (cJSON_IsArray(node)) {
    const cJSON *child;
    cJSON_ArrayForEach(child, node) collect(name, child);
    return;
  }
  if (!cJSON_IsNumber(node))
    fail("Output '%s': every leaf must be a number holding a term handle (term_t), in arrays to the output's shape", name);
  double handle = node->valuedouble;
  if (handle != (double)(term_t)handle || handle < 0)
    fail("Output '%s': %.17g is not a term handle", name, handle);
  term_t t = (term_t)handle;
  int is_bool = yices_term_is_bool(t), is_int = yices_term_is_int(t);
  if (!is_bool && !is_int) {
    if (yices_error_code() != 0) yices_fail("Output leaf is not a term");
    fail("Output '%s': term %d is neither an integer nor a Boolean term (a real, bit-vector or other term)", name, (int)t);
  }
  if (n_leaves == cap_leaves) {
    cap_leaves = cap_leaves ? 2 * cap_leaves : 64;
    leaves = realloc(leaves, cap_leaves * sizeof *leaves);
    leaf_is_bool = realloc(leaf_is_bool, cap_leaves * sizeof *leaf_is_bool);
  }
  leaves[n_leaves] = t;
  leaf_is_bool[n_leaves++] = is_bool;
}

/* ---- timed checks ---- */
static context_t *volatile running;
static void on_alarm(int sig) {
  (void)sig;
  context_t *c = running;
  if (c) yices_stop_search(c);
}

/* One check within the deadline. *timed_out is set when the deadline ended it. */
static smt_status_t check(context_t *ctx, int *timed_out) {
  double left = deadline - now();
  *timed_out = 0;
  if (left <= 0.01) {
    *timed_out = 1;
    return YICES_STATUS_INTERRUPTED;
  }
  struct itimerval timer = {{0, 0}, {(time_t)left, (suseconds_t)((left - (time_t)left) * 1e6)}};
  struct itimerval off = {{0, 0}, {0, 0}};
  running = ctx;
  setitimer(ITIMER_REAL, &timer, NULL);
  smt_status_t st = yices_check_context(ctx, NULL);
  setitimer(ITIMER_REAL, &off, NULL);
  running = NULL;
  if (st == YICES_STATUS_INTERRUPTED || (st == YICES_STATUS_UNKNOWN && now() >= deadline - 0.05)) *timed_out = 1;
  return st;
}

/* ---- reading a solution ---- */
static mpz_t *leaf_int; /* the last solution read, in leaf order */
static int *leaf_bool;
static size_t leaf_cursor;

static cJSON *read_node(const cJSON *node, model_t *mdl) {
  if (cJSON_IsArray(node)) {
    cJSON *array = cJSON_CreateArray();
    const cJSON *child;
    cJSON_ArrayForEach(child, node) cJSON_AddItemToArray(array, read_node(child, mdl));
    return array;
  }
  size_t i = leaf_cursor++;
  if (leaf_is_bool[i]) {
    int32_t b;
    if (yices_get_bool_value(mdl, leaves[i], &b) < 0) yices_fail("Cannot read a Boolean output");
    leaf_bool[i] = b != 0;
    return cJSON_CreateBool(b != 0);
  }
  if (yices_get_mpz_value(mdl, leaves[i], leaf_int[i]) < 0) yices_fail("Cannot read an integer output");
  char *digits = mpz_get_str(NULL, 10, leaf_int[i]); /* exact: no 32- or 64-bit limit */
  cJSON *raw = cJSON_CreateRaw(digits);
  free(digits);
  return raw;
}

static cJSON *read_outputs(context_t *ctx) {
  model_t *mdl = yices_get_model(ctx, 1);
  if (!mdl) yices_fail("Cannot get a model");
  leaf_cursor = 0;
  cJSON *values = cJSON_CreateObject();
  const cJSON *item;
  cJSON_ArrayForEach(item, outputs) cJSON_AddItemToObject(values, item->string, read_node(item, mdl));
  yices_free_model(mdl);
  return values;
}

static void emit_solution(cJSON *values) { /* takes ownership */
  cJSON *rec = cJSON_CreateObject();
  cJSON_AddStringToObject(rec, "type", "solution");
  cJSON_AddItemToObject(rec, "values", values);
  record(rec);
}

int main(void) {
  t0 = now();
  protocol = fdopen(dup(1), "w");
  if (!protocol) return 1;
  dup2(2, 1);

  size_t cap = 1 << 16, len = 0, got;
  char *text = malloc(cap + 1);
  while ((got = fread(text + len, 1, cap - len, stdin)) > 0) {
    len += got;
    if (len == cap) text = realloc(text, (cap *= 2) + 1);
  }
  text[len] = 0;
  cJSON *request = cJSON_Parse(text);
  free(text);
  if (!cJSON_IsObject(request)) fail("The request is not a JSON object");
  const cJSON *budget = cJSON_GetObjectItemCaseSensitive(request, "execution_timeout");
  const cJSON *limit_item = cJSON_GetObjectItemCaseSensitive(request, "solution_limit");
  const cJSON *instance = cJSON_GetObjectItemCaseSensitive(request, "instance");
  if (!cJSON_IsNumber(budget) || !cJSON_IsNumber(limit_item) || !cJSON_IsObject(instance))
    fail("The request lacks execution_timeout, solution_limit or instance");
  long long limit = (long long)limit_item->valuedouble;
  if (limit < 1) fail("solution_limit must be positive");
  read_seconds = now() - t0;
  /* Finish a little before the runner's own timer so that the status is ours. */
  deadline = t0 + (budget->valuedouble - 0.3 > 0.1 ? budget->valuedouble - 0.3 : 0.1);
  signal(SIGALRM, on_alarm);

  yices_init();
  yices_clear_error();
  outputs = cJSON_CreateObject();
  double building = now();
  context_t *ctx = create_model(instance, outputs);
  build_seconds = now() - building;
  /* A builder or an assertion that failed inside create_model leaves its error in Yices's error
   * report even when the submission ignored the return value: report it, not a wrong model. */
  if (yices_error_code() != 0) yices_fail("Yices reported an error while create_model ran");
  if (!ctx) fail("create_model returned no context");
  if (!cJSON_IsObject(outputs) || !outputs->child) fail("create_model declared no outputs");
  const cJSON *item;
  cJSON_ArrayForEach(item, outputs) {
    if (!item->string) fail("Every output needs a name");
    collect(item->string, item);
  }
  leaf_int = malloc((n_leaves ? n_leaves : 1) * sizeof *leaf_int);
  leaf_bool = calloc(n_leaves ? n_leaves : 1, sizeof *leaf_bool);
  for (size_t i = 0; i < n_leaves; i++) mpz_init(leaf_int[i]);

  /* Enumerate: after each solution, a no-good over the declared output leaves only (an integer
   * leaf differs from its value, a Boolean leaf is negated), so two solutions are distinct only
   * if they differ in a declared output. UNSAT then means the search is exhausted. */
  char **seen = NULL;
  size_t n_seen = 0;
  long long count = 0;
  term_t *differs = malloc((n_leaves ? n_leaves : 1) * sizeof *differs);
  int timed_out;
  for (;;) {
    smt_status_t st = check(ctx, &timed_out);
    if (timed_out) finish("timeout", "");
    if (st == YICES_STATUS_UNSAT) finish(count ? "complete" : "unsat", "");
    if (st == YICES_STATUS_UNKNOWN) yices_fail("Yices returned unknown");
    if (st != YICES_STATUS_SAT) yices_fail("Yices check failed");
    cJSON *values = read_outputs(ctx);
    char *key = cJSON_PrintUnformatted(values);
    int fresh = 1;
    for (size_t i = 0; i < n_seen && fresh; i++)
      if (!strcmp(seen[i], key)) fresh = 0;
    if (fresh) {
      seen = realloc(seen, (n_seen + 1) * sizeof *seen);
      seen[n_seen++] = key;
      emit_solution(values);
      if (++count >= limit) finish("limit", "");
    } else {
      free(key);
      cJSON_Delete(values);
    }
    for (size_t i = 0; i < n_leaves; i++) {
      if (leaf_is_bool[i]) differs[i] = leaf_bool[i] ? yices_not(leaves[i]) : leaves[i];
      else differs[i] = yices_arith_neq_atom(leaves[i], yices_mpz(leaf_int[i]));
      if (differs[i] < 0) yices_fail("Cannot build a no-good");
    }
    term_t nogood = n_leaves ? yices_or((uint32_t)n_leaves, differs) : yices_false();
    if (nogood < 0 || yices_assert_formula(ctx, nogood) < 0)
      yices_fail("Cannot assert a no-good into the context create_model returned");
  }
}
