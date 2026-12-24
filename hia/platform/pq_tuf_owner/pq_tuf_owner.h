#ifndef TRNM_HIA_PQ_TUF_OWNER_H
#define TRNM_HIA_PQ_TUF_OWNER_H
#include <stdint.h>
#include "../pq_auth/pq_auth.h"
#ifdef __cplusplus
extern "C" {
#endif
/* Live native handles only. Values are immutable normalized JVT1 Values.
 * Views borrow their particular owner. This interface never accepts a digest,
 * a domain prefix, or a caller-asserted authenticated observation. */
typedef struct trnm_tuf_value trnm_tuf_value;
typedef struct { uint64_t status; trnm_tuf_value *value; } trnm_tuf_result;
enum trnm_tuf_abi_status { TRNM_TUF_ABI_OK=0, TRNM_TUF_ABI_ALLOCATION=103, TRNM_TUF_ABI_ARGUMENT=104, TRNM_TUF_ABI_INTERNAL=105 };
enum trnm_tuf_value_kind { TRNM_TUF_VALUE=1, TRNM_TUF_SIGNATURE=2, TRNM_TUF_BORROWED_OBSERVATION=3,
 TRNM_TUF_OWNED_OBSERVATION=4, TRNM_TUF_ERROR_TEXT=5, TRNM_TUF_ERROR=255 };
enum trnm_tuf_error { TRNM_TUF_SCHEME=1, TRNM_TUF_METADATA_OBJECT=2, TRNM_TUF_INTEGER=3, TRNM_TUF_LIMIT=4, TRNM_TUF_CRYPTO=5 };
trnm_tuf_result trnm_tuf_value_from_jvt1(const uint8_t *, uint64_t);
trnm_pq_view trnm_tuf_value_jvt1(const trnm_tuf_value *);
trnm_tuf_result trnm_tuf_sign_v1(const trnm_pq_value *, const uint8_t *, uint64_t, const trnm_tuf_value *);
/* Borrowed verification keeps the same Value; that Value must remain live and
 * immutable until the observation is dropped. Owned verification clones the
 * Value before verification and owns that independent copy. Neither consumes
 * the supplied PQ owner or original Value. */
trnm_tuf_result trnm_tuf_verify_borrowed_v1(const trnm_pq_value *, const uint8_t *, uint64_t, const trnm_tuf_value *, const uint8_t *, uint64_t);
trnm_tuf_result trnm_tuf_verify_owned_v1(const trnm_pq_value *, const uint8_t *, uint64_t, const trnm_tuf_value *, const uint8_t *, uint64_t);
const trnm_tuf_value *trnm_tuf_observation_signed_value(const trnm_tuf_value *);
trnm_pq_view trnm_tuf_observation_signer_key_id(const trnm_tuf_value *);
trnm_pq_view trnm_tuf_signature_bytes(const trnm_tuf_value *);
uint64_t trnm_tuf_error_code(const trnm_tuf_value *);
uint64_t trnm_tuf_crypto_error_code(const trnm_tuf_value *);
uint64_t trnm_tuf_crypto_error_detail_a(const trnm_tuf_value *);
uint64_t trnm_tuf_crypto_error_detail_b(const trnm_tuf_value *);
trnm_tuf_result trnm_tuf_error_display(const trnm_tuf_value *);
trnm_pq_view trnm_tuf_error_text_bytes(const trnm_tuf_value *);
uint64_t trnm_tuf_kind(const trnm_tuf_value *);
/* Exclusive ownership required. Do not drop a borrowed Value pointer returned
 * by an observation getter. Null is accepted. All owned heap storage is wiped. */
uint64_t trnm_tuf_drop(trnm_tuf_value *);
#ifdef __cplusplus
}
#endif
#endif
