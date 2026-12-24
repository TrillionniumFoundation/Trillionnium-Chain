#ifndef TRNM_HIA_PQ_RELEASE_OWNER_H
#define TRNM_HIA_PQ_RELEASE_OWNER_H
#include <stdint.h>
#include "../pq_auth/pq_auth.h"
#ifdef __cplusplus
extern "C" {
#endif
/* Linux x86-64 SysV. Live opaque handles only; immutable shared borrows.
 * Every operation borrows input and creates independent owned results.
 * Successful status zero can return an ERROR object, preserving original errors.
 * A nonzero ABI status (103 allocation, 104 argument, 105 internal) has NULL value.
 * Drop requires exclusive custody. NULL drop is harmless.
 * All pointer/length pairs must denote live stable readable regions; these APIs
 * do not validate arbitrary foreign, stale or concurrently mutated addresses. */
typedef struct trnm_pq_release_value trnm_pq_release_value;
typedef struct { uint64_t status; trnm_pq_release_value *value; } trnm_pq_release_result;
typedef struct { const uint8_t *data; uint64_t size; } trnm_pq_release_view;
enum trnm_pq_release_kind {
 TRNM_RELEASE_ROOT=1, TRNM_RELEASE_INITIAL_MATERIAL=2,
 TRNM_RELEASE_INITIAL_AUTHORITY=3, TRNM_RELEASE_ROOT_MESSAGE=4,
 TRNM_RELEASE_ROOT_DIGEST=5, TRNM_RELEASE_ERROR_TEXT=6,
 TRNM_RELEASE_ERROR=255
};
/* RLR1 is a typed, canonical BTreeMap transport; see abi.json.
 * It is not signed root metadata, a network decoder or a trust assertion. */
trnm_pq_release_result trnm_pq_release_root_from_rlr1(const uint8_t *, uint64_t);
trnm_pq_release_view trnm_pq_release_root_rlr1(const trnm_pq_release_value *);
trnm_pq_release_result trnm_pq_release_root_signing_message(const trnm_pq_release_value *);
trnm_pq_release_result trnm_pq_release_root_digest(const trnm_pq_release_value *);
trnm_pq_release_result trnm_pq_release_initial_prepare_pinned(const trnm_pq_release_value *, const uint8_t[32], uint64_t);
uint64_t trnm_pq_release_initial_matches_root(const trnm_pq_release_value *, const trnm_pq_release_value *, const uint8_t[32]);
trnm_pq_release_result trnm_pq_release_bootstrap_pinned(const trnm_pq_release_value *, const uint8_t[32], uint64_t);
trnm_pq_release_result trnm_pq_release_bootstrap_pinned_with_material(const trnm_pq_release_value *, const uint8_t[32], uint64_t, const trnm_pq_release_value *);
/* The initial authority has private empty maps and this call's own time/checkpoint.
 * This component exports no accept, rotate, recover or publication capability. */
trnm_pq_release_view trnm_pq_release_authority_checkpoint(const trnm_pq_release_value *);
trnm_pq_release_view trnm_pq_release_authority_root_digest(const trnm_pq_release_value *);
uint64_t trnm_pq_release_authority_root_generation(const trnm_pq_release_value *);
uint64_t trnm_pq_release_authority_role_version(const trnm_pq_release_value *, uint64_t);
trnm_pq_release_view trnm_pq_release_authority_current_content(const trnm_pq_release_value *, uint64_t);
trnm_pq_release_view trnm_pq_release_message_bytes(const trnm_pq_release_value *);
trnm_pq_release_view trnm_pq_release_digest_bytes(const trnm_pq_release_value *);
trnm_pq_release_view trnm_pq_release_text_bytes(const trnm_pq_release_value *);
uint64_t trnm_pq_release_error_code(const trnm_pq_release_value *);
trnm_pq_release_result trnm_pq_release_error_display(const trnm_pq_release_value *);
uint64_t trnm_pq_release_kind(const trnm_pq_release_value *);
uint64_t trnm_pq_release_drop(trnm_pq_release_value *);
#ifdef __cplusplus
}
#endif
#endif
