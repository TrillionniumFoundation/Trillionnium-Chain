#ifndef TRNM_WORKER_PRIVATE_AUTOMATIC_CONTINUATION_V3_H
#define TRNM_WORKER_PRIVATE_AUTOMATIC_CONTINUATION_V3_H
#include <stdint.h>
#include <stddef.h>
#include "../worker_private_automatic_submission_v2/worker_private_automatic_submission_v2.h"
#ifdef __cplusplus
extern "C" {
#endif

typedef struct trnm_worker_private_automatic_token_v3 trnm_worker_private_automatic_token_v3;
enum trnm_worker_private_automatic_phase_v3 {
    TRNM_WPAC_REQUEST_ERROR = 1, TRNM_WPAC_NEEDS_RESOURCES = 2,
    TRNM_WPAC_AWAIT_CLOCK = 3, TRNM_WPAC_FAILURE_HELD = 4,
    TRNM_WPAC_SUCCESS_HELD = 5, TRNM_WPAC_CONSUMED = 6
};
typedef struct { uint64_t words[64]; } trnm_worker_private_automatic_view_v3_data;
typedef struct {
    uint64_t magic, version, previous_phase;
    int64_t parent_close_return, file_close_return, fd_after_close;
    uint64_t context_before_close, context_after_close, context_after_release;
    int64_t mapping_release_return;
} trnm_worker_private_automatic_release_v3_data;

/* Unsafe platform ABI: all extents must be live, non-overflowing and disjoint.
 * Path/request remain immutable and alive until release. One thread owns the
 * opaque token; copying token pointers never duplicates ownership. Never call
 * a frozen legacy owner entry while this token holds its non-recursive native
 * context. Raw ABI alone cannot create a Rust guard or Rust mutex poisoning.
 *
 * prepare performs actual HIA admission and parent mkdir before resources.
 * A zero ABI status publishes exactly one token in RequestError or
 * NeedsResources. Business status is in the view, not this ABI return word.
 * Nonzero early ABI/allocation return leaves the output slot unchanged.
 */
uint64_t trnm_worker_private_automatic_prepare_v3(
    trnm_worker_private_owner_v1 *, const uint8_t *, size_t,
    const uint8_t *, size_t, trnm_worker_private_automatic_token_v3 **);
/* Caller must already hold its real Rust MutexGuard, before this native call.
 * Every accepted acquire retains native context and optional File on failure.
 * Retained history returns SuccessHeld with zero clock calls; fresh history
 * completes replay/hash then returns AwaitClock. No clock callback is invoked.
 */
uint64_t trnm_worker_private_automatic_acquire_v3(trnm_worker_private_automatic_token_v3 *);
/* Resume exactly once with the actual Rust u128 sample, low then high word.
 * No File reopen, unlock/reacquire or second native clock call is performed.
 */
uint64_t trnm_worker_private_automatic_resume_v3(trnm_worker_private_automatic_token_v3 *, uint64_t, uint64_t);
/* View words: magic/version/phase/status/fd/context-held/token/4096;
 * history-pointer/count; diagnostic-pointer/published-bytes/allocation-bytes;
 * active/sample-count/reserved; 40 result words; 8 actual commitment words.
 * All pointers are immutable loans ending at next transition or release.
 */
uint64_t trnm_worker_private_automatic_view_v3(const trnm_worker_private_automatic_token_v3 *, trnm_worker_private_automatic_view_v3_data *);
/* Every valid release consumes BEFORE cleanup, including munmap/close failure.
 * Never retry a consumed token. Earlier ABI refusal changes no token/output.
 * Invalid/unmapped stale pointers are not probed safely by this raw contract.
 * Rust must construct an owned error/return value before release, then drop its
 * genuine guard only after native parent/memory/File/context cleanup returns.
 */
uint64_t trnm_worker_private_automatic_release_v3(trnm_worker_private_automatic_token_v3 *, trnm_worker_private_automatic_release_v3_data *);
#ifdef __cplusplus
}
static_assert(sizeof(trnm_worker_private_automatic_view_v3_data) == 512, "view extent");
static_assert(sizeof(trnm_worker_private_automatic_release_v3_data) == 80, "release extent");
#else
_Static_assert(sizeof(trnm_worker_private_automatic_view_v3_data) == 512, "view extent");
_Static_assert(sizeof(trnm_worker_private_automatic_release_v3_data) == 80, "release extent");
#endif
#endif
