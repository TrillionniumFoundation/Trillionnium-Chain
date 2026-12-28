/* Test-only foreign provider. Never included in either native archive. */
#include "bridge.h"

static uint64_t configured_result;
static uint32_t configured_fault;

void trnm_tgc_fault_config(uint64_t result, uint32_t fault) {
    configured_result = result;
    configured_fault = fault;
}

#ifdef TRNM_TGC_DIRECT_TEST_ABI
uint64_t
#else
uint32_t
#endif
trnm_mempool_terminal_gc_hia_v1(const void *input, uint64_t input_len,
                               void *output, uint64_t output_len,
                               void *scratch, uint64_t scratch_len) {
    uint8_t *out = output;
    if (configured_result == 0 && output_len >= 24) {
        trnm_tgc_put(out, 0);
        trnm_tgc_put(out + 8, 1);
        trnm_tgc_put(out + 16, 199);
    }
    if (configured_fault == 1 && input_len) ((uint8_t *)input)[0] ^= 1;
    if (configured_fault == 2 && scratch_len) ((uint8_t *)scratch)[0] ^= 1;
    if (configured_fault == 3 && output_len) out[0] ^= 1;
    if (configured_fault == 4 && output_len) out[output_len - 1] ^= 1;
#ifdef TRNM_TGC_DIRECT_TEST_ABI
    return configured_result;
#else
    return (uint32_t)configured_result;
#endif
}
