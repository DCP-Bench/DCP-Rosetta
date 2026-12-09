#ifndef DCP_H
#define DCP_H
/* The entrypoint of a yices_c submission. The runner force-includes this header (gcc -include)
 * before the submission, so a create_model with another signature fails to compile; driver.c
 * includes it too. A submission is plain Yices C and includes <yices.h> and <cjson/cJSON.h>
 * itself; it does not need this file.
 *
 *     context_t *create_model(const cJSON *instance, cJSON *outputs);
 *
 * create_model builds a context holding the model and returns it, and adds each declared output
 * to `outputs`: a cJSON tree whose leaves are numbers holding term handles (term_t), nested in
 * arrays to the output's shape. The driver (driver.c) owns main(), yices_init(), the checks, the
 * enumeration and the protocol. There is no objective: yices_c is satisfaction-only.
 *
 * <gmp.h> comes first so that <yices.h> declares its GMP functions (yices_get_mpz_value ...)
 * whether or not the submission includes <gmp.h> itself. */
#include <gmp.h>
#include <yices.h>
#include <cjson/cJSON.h>

context_t *create_model(const cJSON *instance, cJSON *outputs);
#endif
