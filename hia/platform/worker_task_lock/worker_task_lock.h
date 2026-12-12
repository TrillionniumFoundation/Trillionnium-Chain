#ifndef TRNM_WORKER_TASK_LOCK_V1_H
#define TRNM_WORKER_TASK_LOCK_V1_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Linux x86-64 System V. Keep the loaded image alive until every owner is
 * released. Owners require exclusive access during calls; each successful
 * acquire publishes its own live descriptor, never a historical boolean.
 */
typedef struct trnm_worker_task_lock_owner trnm_worker_task_lock_owner;
typedef struct {
    uint64_t magic;
    int64_t fd;
    uint64_t path_length, dev, ino, mode, nlink;
    uint64_t uid, size, writable, create, last_successful_lock_mode;
} trnm_worker_task_lock_snapshot;
/* Paths are raw Unix bytes. Null path is valid only for zero length. Length
 * must be <= INT64_MAX - 128, the native allocation representation bound.
 * All spans and output slots must be valid, live and disjoint for the call.
 * A successful nonblocking acquire returns status0/acquired1 and a new owner.
 * Busy returns status0/acquired0 and leaves the owner output slot untouched.
 * Errors leave both output slots untouched. Actual parent directory creation
 * can remain after a later error. Files are never truncated or unlinked.
 * Status high32: 1 std::io, 2 rustix, 3 retained journal semantic reason,
 * 4 ABI, 5 native allocation errno, 6 internal HIA transport disagreement.
 * The original Rust allocator panic/unwind and cleanup-fault parity is not
 * claimed. There is no custom operational pathname or task-id cap.
 */
uint64_t trnm_worker_task_lock_acquire_v1(const uint8_t *, uint64_t, uint64_t,
                                        trnm_worker_task_lock_owner **, uint64_t *);
/* Real descriptor metadata for observation only. fd is borrowed; do not close,
 * unlock or mutate it while owned. A qualification consumer may dup it to
 * observe the shared open file description without supplying authority.
 */
uint64_t trnm_worker_task_lock_snapshot_v1(const trnm_worker_task_lock_owner *,
                                         trnm_worker_task_lock_snapshot *);
/* One explicit flock(LOCK_UN), ignoring its result as original Drop does,
 * followed by the exact qualified File close and native owner unmap. An
 * unsuccessful unmap leaves the released-fd allocation available for retry.
 * Ordinary success consumes the owner. No operation uses an already released
 * owner; a copied pointer does not create a second ownership right.
 */
uint64_t trnm_worker_task_lock_release_v1(trnm_worker_task_lock_owner *);
typedef uint64_t (*trnm_worker_task_lock_acquire_fn)(const uint8_t *, uint64_t, uint64_t,
                                                  trnm_worker_task_lock_owner **, uint64_t *);
typedef uint64_t (*trnm_worker_task_lock_observe_fn)(const trnm_worker_task_lock_owner *,
                                                  trnm_worker_task_lock_snapshot *);
typedef uint64_t (*trnm_worker_task_lock_release_fn)(trnm_worker_task_lock_owner *);
#ifdef __cplusplus
}
#endif
#endif
