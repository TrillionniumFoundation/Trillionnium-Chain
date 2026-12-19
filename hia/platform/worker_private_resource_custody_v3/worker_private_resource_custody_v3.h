#ifndef TRNM_WORKER_PRIVATE_RESOURCE_CUSTODY_V3_H
#define TRNM_WORKER_PRIVATE_RESOURCE_CUSTODY_V3_H
#include <stdint.h>
#include "../worker_private_manual_append/worker_private_manual_append.h"
#ifdef __cplusplus
extern "C" {
#endif

/* Resource prerequisite only: no validation/replay, clock, record construction,
 * append, fsync or successful-submission result. The existing v1/v2 ABI is not
 * changed or redirected. All calls use the one existing native owner context.
 *
 * A successful acquire retains that native context, one File and its flock in
 * an owned mapping until release. It does not unwind through an FFI call.
 * Rust-unwind integration must hold its real Rust MutexGuard before acquire
 * and until after release. The safe Rust facade enforces this and lets that
 * guard poison during actual Rust unwind. This raw resource ABI alone supplies
 * no Rust mutex/poison state. Legacy calls bypass the new Rust custodian.
 *
 * The parent already exists. Path is a live, NUL-terminated raw Unix path for
 * the acquire call. Token pointers are MOVE-ONLY and thread-affine; they cannot
 * be forged, copied, released while borrowed, or used after release. Native
 * pointer validation is not a substitute for those ownership requirements.
 *
 * Acquire/release output spans must be live, writable and disjoint from the
 * context, path and token. A valid release CONSUMES the token before closing
 * the File, even if close or munmap subsequently returns an error. Its nonzero
 * cleanup status does not authorize a retry. If munmap fails, an inactive
 * mapping can remain, but it owns no File/context and must not be released
 * again. Early ABI refusal, before entering valid cleanup, leaves a live token
 * and the release observation unchanged. Already-unmapped pointers must never
 * be passed back to any function; this is not general stale-pointer checking.
 */
typedef struct trnm_worker_private_resource_token_v3 trnm_worker_private_resource_token_v3;
typedef struct trnm_worker_private_resource_release_observation_v3 {
    uint64_t magic, version;
    int64_t file_close_return;
    uint64_t context_before_close, context_after_close;
    int64_t fd_after_close;
    uint64_t context_after_release;
    int64_t mapping_release_return;
} trnm_worker_private_resource_release_observation_v3;

uint64_t trnm_worker_private_resource_acquire_v3(
    trnm_worker_private_owner_v1 *context, const unsigned char *path,
    trnm_worker_private_resource_token_v3 **owned_token);
uint64_t trnm_worker_private_resource_release_v3(
    trnm_worker_private_resource_token_v3 *owned_token,
    trnm_worker_private_resource_release_observation_v3 *observation);
int64_t trnm_worker_private_resource_fd_v3(
    const trnm_worker_private_resource_token_v3 *borrowed_token);
uint64_t trnm_worker_private_resource_metadata_v3(
    const trnm_worker_private_resource_token_v3 *borrowed_token,
    unsigned char normalized_metadata[144]);
uint64_t trnm_worker_private_resource_context_state_v3(
    const trnm_worker_private_owner_v1 *context);

#ifdef __cplusplus
}
#endif
#endif
