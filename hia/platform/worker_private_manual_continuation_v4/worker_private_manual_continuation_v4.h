#ifndef TRNM_WORKER_PRIVATE_MANUAL_CONTINUATION_V4_H
#define TRNM_WORKER_PRIVATE_MANUAL_CONTINUATION_V4_H
#include <stddef.h>
#include <stdint.h>
#include "../worker_private_automatic_submission_v2/worker_private_automatic_submission_v2.h"
#ifdef __cplusplus
extern "C" {
#endif

/* Private continuation ABI. A token is unique, thread-affine and unforgeable
 * through the safe Rust owner. Unsafe callers must supply live disjoint spans.
 * Only the actual Rust custodian may call acquire while its guard is held.
 * The C/C++ qualification covers preparation/refusal/lifetime controls only;
 * it does not provide an independent replacement for that Rust guard.
 */
typedef struct trnm_worker_private_manual_pending_v4 trnm_worker_private_manual_pending_v4;
typedef struct { uint64_t words[64]; } trnm_worker_private_manual_view_result_v4;
typedef struct { uint64_t words[10]; } trnm_worker_private_manual_release_v4;

uint64_t trnm_worker_private_raw_prepare_v4(
    trnm_worker_private_owner_v1 *, const uint8_t *, size_t,
    const uint8_t *, size_t, trnm_worker_private_manual_pending_v4 **);
uint64_t trnm_worker_private_typed_prepare_v4(
    trnm_worker_private_owner_v1 *, const uint8_t *, size_t,
    const uint8_t *, size_t, trnm_worker_private_manual_pending_v4 **);
uint64_t trnm_worker_private_manual_acquire_v4(trnm_worker_private_manual_pending_v4 *);
/* Receives the one actual Rust u128 sample after both genuine HIA templates,
 * before parent mkdir/Rust guard/native context/File. No native clock call. */
uint64_t trnm_worker_private_typed_resume_v4(trnm_worker_private_manual_pending_v4 *, uint64_t, uint64_t);
uint64_t trnm_worker_private_manual_view_v4(
    const trnm_worker_private_manual_pending_v4 *, trnm_worker_private_manual_view_result_v4 *);
/* Every admitted release consumes resource rights before close. Early ABI
 * refusal makes no writes. An admitted nonzero result never permits retry.
 * The inactive frame retains only typed outer mappings; callers next drop the
 * actual Rust guard, then call destroy exactly once. */
uint64_t trnm_worker_private_manual_release_resources_v4(
    trnm_worker_private_manual_pending_v4 *, trnm_worker_private_manual_release_v4 *);
/* Requires an actual inactive token from release_resources. It consumes that
 * right before any munmap. Even a failed final munmap leaves a non-retryable
 * inactive mapping; it cannot close any File or release a context again. */
uint64_t trnm_worker_private_manual_destroy_v4(trnm_worker_private_manual_pending_v4 *, int64_t *);

#ifdef __cplusplus
}
#endif
#endif
