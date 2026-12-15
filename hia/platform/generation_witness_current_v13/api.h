#ifndef TRNM_WITNESS_CURRENT_V13_H
#define TRNM_WITNESS_CURRENT_V13_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Physical actions: 1 actual Instant clock, 2 entropy, 3 sign+selfverify,
 * 4 exchange, 5 verify. No checkpoint decision or availability input.
 * All clocks are nanoseconds from one immutable Instant epoch.
 * Exchange reconstructs that exact epoch + requested deadline. */
typedef uint64_t (*trnm_witness_current_v13_effect)(
    void *context, uint64_t action, const unsigned char *request,
    uint64_t request_bytes, unsigned char *response, uint64_t capacity);
typedef void (*trnm_witness_current_v13_audit)(
    void *context, uint64_t event, const unsigned char *raw, uint64_t bytes,
    const unsigned char *state, uint64_t state_bytes);
/* WCN1 + actual binding ID64 + bound writer ID32 + owned signing key ID32.
 * Canonical binding/SPKI construction and independent pin remain required.
 * Contexts and image outlive this exclusive owner. Audit is a trusted
 * read-only synchronous borrow, when supplied. */
void *trnm_witness_current_v13_new(
    const unsigned char *input, uint64_t input_bytes,
    trnm_witness_current_v13_effect effect, void *effect_context,
    trnm_witness_current_v13_audit audit, void *audit_context);
/* Exactly 72 bytes, big-endian sequence8 + root64, on success0 only.
 * Other returns leave output untouched. Current is not a lease. */
uint64_t trnm_witness_current_v13_current(
    void *owner, unsigned char *output, uint64_t capacity);
uint64_t trnm_witness_current_v13_is_unavailable(void *owner);
uint64_t trnm_witness_current_v13_close(void *owner);
#ifdef __cplusplus
}
#endif
#endif
