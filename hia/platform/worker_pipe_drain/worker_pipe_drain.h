#ifndef TRNM_WORKER_PIPE_DRAIN_H
#define TRNM_WORKER_PIPE_DRAIN_H
#include <stdint.h>
/* These signatures bind the exact entry offsets in abi.json. The static ELF
 * has no dynamic symbols; a native composition may bind its RX image directly.
 * All non-null handles and output pointers must be live, accessible and exact.
 * Mutating operations/release require exclusive ownership of the handle/fds.
 */
typedef struct trnm_worker_pipe_owner trnm_worker_pipe_owner;
typedef struct { const uint8_t *data; uint64_t size; } trnm_worker_pipe_view;
typedef struct {
    uint64_t magic, remaining;
    int64_t stdout_fd, stderr_fd;
    uint64_t stdout_size, stderr_size, prepared, allocation_bytes;
    uint64_t stdout_read_attempts, stderr_read_attempts;
} trnm_worker_pipe_snapshot;
/* adopt: on non-null both read fds transfer; -1 means absent. On null no fd
 * transfers. Live fds must be distinct. An allocation failure returns null. */
typedef trnm_worker_pipe_owner *(*trnm_worker_pipe_adopt_fn)(int64_t, int64_t);
/* prepare/nonblocking success=0. step success=0/1 progress, both=bit0 stdout
 * progress|bit1 stderr progress. Errors=(category<<32)|positive errno, with
 * category 1 std::io, 2 rustix, 3 original output limit, 4 invalid ABI input.
 * Output-limit/invalid-input carry errno zero. Refusals preserve earlier reads.
 */
/* Standalone borrowed nonblocking accepts 0..INT32_MAX only; other integers
 * are refused before any syscall, so high bits cannot alias a live fd. */
typedef uint64_t (*trnm_worker_pipe_nonblocking_fn)(int64_t);
typedef uint64_t (*trnm_worker_pipe_prepare_fn)(trnm_worker_pipe_owner *);
typedef uint64_t (*trnm_worker_pipe_step_fn)(trnm_worker_pipe_owner *, uint64_t);
typedef uint64_t (*trnm_worker_pipe_both_fn)(trnm_worker_pipe_owner *);
typedef trnm_worker_pipe_view (*trnm_worker_pipe_view_fn)(const trnm_worker_pipe_owner *, uint64_t);
typedef uint64_t (*trnm_worker_pipe_snapshot_fn)(const trnm_worker_pipe_owner *, trnm_worker_pipe_snapshot *);
/* Successful release closes remaining fds and unmaps all output storage.
 * On a refused munmap only, the handle remains live with fds already closed.
 * No pointer or view may be used after successful release. */
typedef uint64_t (*trnm_worker_pipe_release_fn)(trnm_worker_pipe_owner *);
#endif
