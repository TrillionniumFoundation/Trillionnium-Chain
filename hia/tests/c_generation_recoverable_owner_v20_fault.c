/* Test-only close wrapper; no production image contains this object. Every
 * non-retained close executes the real native V17 owner exactly once. */
#include <stdint.h>
static uint64_t refusals, refusal_code, cleanup_error, calls;
extern uint64_t __real_trnm_witness_constructor_v17_close(void *);
void trnm_test_v20_control(uint64_t count, uint64_t code, uint64_t after_cleanup) {
    refusals = count; refusal_code = code; cleanup_error = after_cleanup; calls = 0;
}
uint64_t trnm_test_v20_close_calls(void) { return calls; }
uint64_t __wrap_trnm_witness_constructor_v17_close(void *owner) {
    ++calls;
    if (refusals) { --refusals; return refusal_code; }
    uint64_t status = __real_trnm_witness_constructor_v17_close(owner);
    return status == 0 && cleanup_error ? 118 : status;
}
