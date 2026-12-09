/* tiny: a Yices (C) model from DCP Rosetta.
 * Pilot fixture for yices_c: two numbers in 0..n whose sum is n.
 * Run it on a JSON file of instances (after installing Yices 2, cJSON and GMP) with:
 *   cc model_yices_c.c -o tiny -lyices -lcjson && ./tiny instances.json
 */
#include <yices.h>
#include <cjson/cJSON.h>

context_t *create_model(const cJSON *instance, cJSON *outputs) {
  int n = cJSON_GetObjectItem(instance, "n")->valueint;  /* the sum */
  term_t x = yices_new_uninterpreted_term(yices_int_type());
  term_t y = yices_new_uninterpreted_term(yices_int_type());

  context_t *ctx = yices_new_context(NULL);
  yices_assert_formula(ctx, yices_arith_geq_atom(x, yices_int32(0)));
  yices_assert_formula(ctx, yices_arith_leq_atom(x, yices_int32(n)));
  yices_assert_formula(ctx, yices_arith_geq_atom(y, yices_int32(0)));
  yices_assert_formula(ctx, yices_arith_leq_atom(y, yices_int32(n)));
  yices_assert_formula(ctx, yices_arith_eq_atom(yices_add(x, y), yices_int32(n)));

  cJSON_AddNumberToObject(outputs, "x", x);
  cJSON_AddNumberToObject(outputs, "y", y);
  return ctx;
}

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
    cJSON *output;
    cJSON_ArrayForEach(output, outputs) {
      int64_t value;
      yices_get_int64_value(model, output->valueint, &value);
      printf("%s = %" PRId64 "\n", output->string, value);
    }
  } else {
    printf("No solution\n");
  }
  return 0;
}
#endif
