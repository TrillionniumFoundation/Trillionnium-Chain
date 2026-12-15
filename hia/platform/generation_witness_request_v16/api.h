#ifndef TRNM_WITNESS_REQUEST_V16_H
#define TRNM_WITNESS_REQUEST_V16_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Physical actions: 1 actual Instant clock, 2 entropy, 3 sign+selfverify,
 * 4 exchange, 5 verify. No checkpoint decision or availability input.
 * All clocks are nanoseconds from one immutable Instant epoch.
 * Exchange reconstructs that exact epoch + requested deadline. */
typedef uint64_t (*trnm_witness_request_v16_effect)(
    void *context, uint64_t action, const unsigned char *request,
    uint64_t request_bytes, unsigned char *response, uint64_t capacity);
typedef void (*trnm_witness_request_v16_audit)(
    void *context, uint64_t event, const unsigned char *raw, uint64_t bytes,
    const unsigned char *state, uint64_t state_bytes);
/* WCN1 + actual binding ID64 + bound writer ID32 + owned signing key ID32.
 * Canonical binding/SPKI construction and independent pin remain required.
 * Contexts and image outlive this exclusive owner. Audit is a trusted
 * read-only synchronous borrow, when supplied. */
void *trnm_witness_request_v16_new(
    const unsigned char *input, uint64_t input_bytes,
    trnm_witness_request_v16_effect effect, void *effect_context,
    trnm_witness_request_v16_audit audit, void *audit_context);
/* WRQ1 packet168: magic4; operationLE32 (1 Current, 2 advance);
 * inherited_presentLE64; inherited_deadlineLE64 from the same immutable epoch;
 * previous72; next72. A checkpoint is sequenceBE64 + opaque root64.
 * Current requires two zero checkpoints. Absent inherited deadline requires
 * value0; a present value0 is an expired deadline, never an absent deadline.
 * Adapter conversion from an actual Instant saturates a deadline before the
 * immutable epoch to0 and a future nanosecond overflow to UINT64_MAX. This is
 * only scalar time representation; HIA still applies availability/validation
 * ordering and selects the effective deadline from actual physical clocks.
 * HIA selects min(first actual clock + 250000000ns, inherited when present).
 * On success0 output is exactly the authenticated checkpoint72. Advance callers
 * may discard it. All other statuses leave caller output untouched. Authenticated
 * matching CAS success retains its receipt even after its live-use deadline.
 * Current is not a lease. All input/output extents must be valid live borrows
 * and must not overlap owner storage. The input is copied before any callback.
 * Contexts and image remain borrowed; close destroys only the private owner. */
uint64_t trnm_witness_request_v16_request(
    void *owner, const unsigned char *input, uint64_t input_bytes,
    unsigned char *output, uint64_t capacity);
uint64_t trnm_witness_request_v16_is_unavailable(void *owner);
uint64_t trnm_witness_request_v16_close(void *owner);
#ifdef __cplusplus
}
#endif
#endif
