#ifndef TRNM_HIA_STATE_IMPORT_SNAPSHOT_V1_H
#define TRNM_HIA_STATE_IMPORT_SNAPSHOT_V1_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Opaque ownership. This header exposes no HIA state, row token or SQL handle. */
void *trnm_state_import_snapshot_v1_new(void);
uint64_t trnm_state_import_snapshot_v1_invoke(
    void *owner, const unsigned char *input, uint64_t input_len,
    unsigned char **result, uint64_t *result_len);
void trnm_state_import_snapshot_v1_result_free(void *result);
void trnm_state_import_snapshot_v1_free(void *owner);
#ifdef __cplusplus
}
#endif
#endif
