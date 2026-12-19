#ifndef TRNM_HIA_PQ_RELEASE_ROTATION_H
#define TRNM_HIA_PQ_RELEASE_ROTATION_H
#include <stdint.h>
#include "../pq_release_transition/pq_release_transition.h"
#ifdef __cplusplus
extern "C" {
#endif
/* Linux x86-64 SysV. The wrapper exclusively owns a genuine native transition
 * authority and its retained key history. Mutation and destruction require
 * exclusive access; borrowed query bytes must not survive either operation.
 * All spans and opaque inputs are stable, live caller borrows. No foreign state,
 * prepared-verifier map or successful verification assertion is accepted.
 * Independent root/checkpoint pins and owner time remain caller obligations.
 * This component does not persist events or authorize an execution effect. */
typedef struct trnm_pq_rotation_value trnm_pq_rotation_value;
typedef struct { uint64_t status; trnm_pq_rotation_value *value; } trnm_pq_rotation_result;
typedef struct { const uint8_t *data; uint64_t size; } trnm_pq_rotation_view;
enum trnm_pq_rotation_kind {
    TRNM_ROTATION_AUTHORITY=1, TRNM_ROTATION_CHECKPOINT=2,
    TRNM_ROTATION_ERROR_TEXT=3, TRNM_ROTATION_ERROR=255
};
enum trnm_pq_rotation_event_kind {
    TRNM_ROTATION_EVENT_ROOT=1, TRNM_ROTATION_EVENT_RELEASE=2
};
/* Canonical typed event transport. ROOT borrows an initial-owner ROOT and both
 * signer spans. RELEASE borrows transition METADATA and first_signatures;
 * second_signatures must be NULL and second_count must be zero. The complete
 * event array, candidate values and signature spans remain live during replay. */
typedef struct {
    uint64_t kind;
    uint64_t observed_at;
    const void *candidate;
    const trnm_pq_transition_signature *first_signatures;
    uint64_t first_count;
    const trnm_pq_transition_signature *second_signatures;
    uint64_t second_count;
} trnm_pq_rotation_event;
trnm_pq_rotation_result trnm_pq_rotation_bootstrap_pinned(const trnm_pq_release_value *, const uint8_t[32], uint64_t);
trnm_pq_rotation_result trnm_pq_rotation_rotate_root(trnm_pq_rotation_value *, const trnm_pq_release_value *, const trnm_pq_transition_signature *, uint64_t, const trnm_pq_transition_signature *, uint64_t, uint64_t);
trnm_pq_rotation_result trnm_pq_rotation_recover_pinned(const trnm_pq_release_value *, const uint8_t[32], uint64_t, const trnm_pq_rotation_event *, uint64_t, const uint8_t[32]);
/* These two operations return the unchanged transition owner's independently
 * owned result type. Consume them using the transition result API and drop. */
trnm_pq_transition_result trnm_pq_rotation_accept(trnm_pq_rotation_value *, const trnm_pq_transition_value *, const trnm_pq_transition_signature *, uint64_t, uint64_t);
trnm_pq_transition_result trnm_pq_rotation_check_current(const trnm_pq_rotation_value *, uint64_t, const uint8_t[32], const uint8_t[32], uint64_t);
trnm_pq_rotation_view trnm_pq_rotation_authority_checkpoint(const trnm_pq_rotation_value *);
trnm_pq_rotation_view trnm_pq_rotation_authority_root_digest(const trnm_pq_rotation_value *);
uint64_t trnm_pq_rotation_authority_root_generation(const trnm_pq_rotation_value *);
uint64_t trnm_pq_rotation_authority_role_version(const trnm_pq_rotation_value *, uint64_t);
trnm_pq_rotation_view trnm_pq_rotation_authority_current_content(const trnm_pq_rotation_value *, uint64_t);
trnm_pq_rotation_view trnm_pq_rotation_bytes(const trnm_pq_rotation_value *);
uint64_t trnm_pq_rotation_error_code(const trnm_pq_rotation_value *);
trnm_pq_rotation_result trnm_pq_rotation_error_display(const trnm_pq_rotation_value *);
uint64_t trnm_pq_rotation_kind(const trnm_pq_rotation_value *);
uint64_t trnm_pq_rotation_drop(trnm_pq_rotation_value *);
#ifdef __cplusplus
}
#endif
#endif
