#ifndef TRNM_WORKER_JOURNAL_LOCK_V1_H
#define TRNM_WORKER_JOURNAL_LOCK_V1_H
#include <stdint.h>
/* Private Linux x86-64/System V function offsets are bound in abi.json.
 * Map image bytes 0..16383 RX and 16384..20479 RW. Keep one image loaded for
 * every returned owner's lifetime. The embedded file image remains exact.
 * Input paths are arbitrary raw Unix bytes, without a custom pathname cap.
 * Input spans must remain live and immutable throughout a synchronous call.
 * Null input is valid only with zero length; lengths must fit signed 64 bits.
 * Output slots must be live, writable and disjoint from input/owner storage.
 */
typedef struct trnm_worker_journal_file_owner trnm_worker_journal_lock_owner;
typedef struct {
    uint64_t magic;
    int64_t fd;
    uint64_t path_length, dev, ino, mode, nlink;
    uint64_t uid, size, writable, create, last_successful_lock_mode;
} trnm_worker_journal_lock_snapshot;
/* Status zero is success. Nonzero high32: 1 std::io errno, 2 rustix errno,
 * 3 semantic reason, 4 invalid ABI (low0), 5 native allocation errno.
 * Semantic reasons retain the file owner meanings1..7;11 is missing filename.
 * Native allocator failure/unwind/munmap-fault parity is explicitly unclaimed.
 */
typedef uint64_t (*trnm_worker_journal_try_lock_path_fn)(
    const uint8_t *, uint64_t, trnm_worker_journal_lock_owner **, uint64_t *);
/* Try returns acquired1 and publishes owner only after the named-file check.
 * Busy returns status0/acquired0 and leaves the owner output untouched.
 * All error returns leave both output slots untouched. No bounded wait occurs.
 */
typedef uint64_t (*trnm_worker_journal_lock_snapshot_fn)(
    const uint8_t *, uint64_t, trnm_worker_journal_lock_owner **);
/* Snapshot lock creates .<raw basename>.snapshot.lock in the selected parent,
 * waits within the original one fixed500ms deadline, verifies the named inode,
 * and publishes an owned descriptor. Error leaves the output untouched.
 * Both constructors may create directories with mode0777 and actual umask.
 * Existing parent symlinks are followed. Completed directory creation is not
 * rolled back on subsequent failure. Lock files are never unlinked/truncated.
 */
typedef uint64_t (*trnm_worker_journal_lock_observe_fn)(
    const trnm_worker_journal_lock_owner *, trnm_worker_journal_lock_snapshot *);
/* Observation queries real descriptor metadata; it supplies no policy authority.
 * The fd is borrowed and must not be closed by a caller. No implicit flock
 * Unlock is added: the original helpers return File, not TaskExecutionLock.
 */
typedef uint64_t (*trnm_worker_journal_lock_release_fn)(
    trnm_worker_journal_lock_owner *);
/* Release uses the exact embedded file owner's one close attempt and unmap.
 * Original debug pre-close EBADF abort and ignored other close errors remain.
 * A failed native unmap leaves that released-fd owner available for retry.
 */
#endif
