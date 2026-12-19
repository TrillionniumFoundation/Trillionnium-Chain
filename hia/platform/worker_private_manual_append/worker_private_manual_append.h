#ifndef TRNM_WORKER_PRIVATE_MANUAL_APPEND_V1_H
#define TRNM_WORKER_PRIVATE_MANUAL_APPEND_V1_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* One process-local context per loaded owner image. Future automatic adapters
 * must use this exact context and image; no per-path or per-call mutex exists.
 * The context is opaque, immutable to callers, and lives until image unload. */
typedef struct trnm_worker_private_owner_v1 trnm_worker_private_owner_v1;
typedef struct trnm_worker_private_manual_result_v1 {
    uint64_t magic, version, stage, outcome, detail;
    uint64_t initial_bytes, appended_bytes, device, inode;
    int64_t file_close_return, parent_close_return;
    uint64_t local_mutex_released, file_synced, parent_synced, reserved[2];
} trnm_worker_private_manual_result_v1;
trnm_worker_private_owner_v1 *trnm_worker_private_owner_context_v1(void);
/* All spans/result are live caller-owned allocations for the complete call.
 * line is UTF-8; path is raw Unix bytes. The caller keeps both spans immutable.
 * outcome 0:success,1:std IO,2:rustix IO,3:domain,4:ABI,5:allocation.
 * Return = (outcome << 32) | detail. Failed calls may have filesystem effects. */
uint64_t trnm_worker_private_manual_append_v1(
    trnm_worker_private_owner_v1 *owner,
    const unsigned char *path, size_t path_bytes,
    const unsigned char *line, size_t line_bytes,
    trnm_worker_private_manual_result_v1 *result);
#ifdef __cplusplus
}
#endif
#endif
