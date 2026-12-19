#ifndef TRNM_HIA_PQ_RELEASE_TRANSITION_H
#define TRNM_HIA_PQ_RELEASE_TRANSITION_H
#include <stdint.h>
#include "../pq_release_owner/pq_release_owner.h"
#ifdef __cplusplus
extern "C" {
#endif
/* Linux x86-64 SysV. An authority requires exclusive access during accept/drop.
 * Queries borrow immutable state; concurrent mutation or destruction is forbidden.
 * All pointers must denote live documented handles/stable accessible spans.
 * This in-memory release authorization owner supplies no durable commit or
 * execution capability. Trusted time/checkpoint originate with its caller. */
typedef struct trnm_pq_transition_value trnm_pq_transition_value;
typedef struct { uint64_t status; trnm_pq_transition_value *value; } trnm_pq_transition_result;
typedef struct { const uint8_t *data; uint64_t size; } trnm_pq_transition_view;
typedef struct {
    uint8_t key_id[32];
    const uint8_t *signature;
    uint64_t signature_size;
} trnm_pq_transition_signature;
enum trnm_pq_transition_kind {
    TRNM_TRANSITION_AUTHORITY=1, TRNM_TRANSITION_METADATA=2,
    TRNM_TRANSITION_VERIFIED=3, TRNM_TRANSITION_MESSAGE=4,
    TRNM_TRANSITION_UNIT=5, TRNM_TRANSITION_ERROR_TEXT=6,
    TRNM_TRANSITION_ERROR=255
};
/* RLM1: 8-byte RLPMETA1 tag, followed by the 176-byte typed body documented
 * in abi.json. Constructor copies the body. It is not a network decoder. */
trnm_pq_transition_result trnm_pq_transition_metadata_from_rlm1(const uint8_t *, uint64_t);
trnm_pq_transition_result trnm_pq_transition_metadata_signing_message(const trnm_pq_transition_value *);
trnm_pq_transition_result trnm_pq_transition_bootstrap_pinned(const trnm_pq_release_value *, const uint8_t[32], uint64_t);
trnm_pq_transition_result trnm_pq_transition_accept(trnm_pq_transition_value *, const trnm_pq_transition_value *, const trnm_pq_transition_signature *, uint64_t, uint64_t);
trnm_pq_transition_result trnm_pq_transition_check_current(const trnm_pq_transition_value *, uint64_t, const uint8_t[32], const uint8_t[32], uint64_t);
trnm_pq_transition_view trnm_pq_transition_authority_checkpoint(const trnm_pq_transition_value *);
trnm_pq_transition_view trnm_pq_transition_authority_root_digest(const trnm_pq_transition_value *);
uint64_t trnm_pq_transition_authority_root_generation(const trnm_pq_transition_value *);
uint64_t trnm_pq_transition_authority_role_version(const trnm_pq_transition_value *, uint64_t);
trnm_pq_transition_view trnm_pq_transition_authority_current_content(const trnm_pq_transition_value *, uint64_t);
uint64_t trnm_pq_transition_verified_role(const trnm_pq_transition_value *);
uint64_t trnm_pq_transition_verified_version(const trnm_pq_transition_value *);
trnm_pq_transition_view trnm_pq_transition_verified_content(const trnm_pq_transition_value *);
trnm_pq_transition_view trnm_pq_transition_verified_checkpoint(const trnm_pq_transition_value *);
trnm_pq_transition_view trnm_pq_transition_bytes(const trnm_pq_transition_value *);
uint64_t trnm_pq_transition_error_code(const trnm_pq_transition_value *);
trnm_pq_transition_result trnm_pq_transition_error_display(const trnm_pq_transition_value *);
uint64_t trnm_pq_transition_kind(const trnm_pq_transition_value *);
uint64_t trnm_pq_transition_drop(trnm_pq_transition_value *);
#ifdef __cplusplus
}
#endif
#endif
