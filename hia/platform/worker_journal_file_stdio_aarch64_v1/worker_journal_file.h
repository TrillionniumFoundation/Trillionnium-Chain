#ifndef TRNM_WORKER_JOURNAL_FILE_H
#define TRNM_WORKER_JOURNAL_FILE_H
#include <stdint.h>
/* Private Linux AArch64 AAPCS64 callable offsets are specified by abi.json.
 * Map one immutable image per process: bytes 0..8191 RX, final 4096 bytes RW.
 * It must remain loaded throughout all owners' lifetimes. No RWX is required.
 * All non-null pointers must denote live accessible allocations. Caller owns
 * exclusive mutation/release access to each owner. Paths are raw Unix bytes.
 */
typedef struct trnm_worker_journal_file_owner trnm_worker_journal_file_owner;
typedef struct {
    uint64_t magic, allocation_bytes;
    int64_t fd;
    uint64_t path_length, writable, create, last_successful_lock_mode;
    uint64_t open_dev, open_ino, open_mode, open_nlink, open_uid, open_size;
    uint64_t try_lock_calls, lock_for_io_calls, named_check_successes;
} trnm_worker_journal_file_snapshot;
/* Zero is success. Error high32: 1 std::io errno, 2 rustix errno,
 * 3 original semantic reason, 4 invalid private ABI, 5 native allocation errno.
 * Semantic low32: 1 nonregular;2 ownership/mode;3 named-not-regular;
 * 4 dev/ino replacement;5 lock deadline;6 embedded-NUL InvalidInput;
 * 7 creating without write InvalidInput. Category4 has low32 zero.
 * Allocation/clock panic-unwind equivalence with Rust is not claimed.
 */
typedef uint64_t (*trnm_worker_journal_file_open_fn)(
    const uint8_t *path, uint64_t path_length, uint64_t writable, uint64_t create,
    trnm_worker_journal_file_owner **out_owner);
/* Path is copied before open; the caller may release it after return.
 * Output owner pointer remains unchanged on refusal. Empty path is admitted
 * to the original syscall and normally reports ENOENT. Boolean arguments
 * must be 0 or1. No implicit path UTF-8 conversion or parent creation occurs.
 */
typedef uint64_t (*trnm_worker_journal_file_try_lock_fn)(
    trnm_worker_journal_file_owner *, uint64_t exclusive, uint64_t *acquired);
/* EAGAIN returns success and acquired0. A granted lock sets acquired1.
 * Other refusals leave acquired unchanged. Last successful lock mode is
 * diagnostic history only; it never supplies current lock authority.
 */
typedef uint64_t (*trnm_worker_journal_file_lock_for_io_fn)(
    trnm_worker_journal_file_owner *, uint64_t exclusive);
typedef uint64_t (*trnm_worker_journal_file_check_named_fn)(
    trnm_worker_journal_file_owner *);
/* Explicit alternate path, preserving the original check_named_file path input. */
typedef uint64_t (*trnm_worker_journal_file_check_named_at_fn)(
    trnm_worker_journal_file_owner *, const uint8_t *path, uint64_t path_length);
typedef uint64_t (*trnm_worker_journal_file_snapshot_fn)(
    const trnm_worker_journal_file_owner *, trnm_worker_journal_file_snapshot *);
/* Counters are modulo-u64 diagnostics. Snapshot never substitutes for actual
 * fstat/statx/flock. The fd remains privately owned; callers must not close it.
 * Successful release destroys all views. A refused munmap keeps a releasable
 * owner after its one close attempt; the owner no longer retains that fd.
 * File destruction uses the original debug pre-close F_GETFD EBADF abort.
 * Other close errors are ignored without retry and can leave the actual
 * kernel descriptor open after release, matching original File drop.
 */
typedef uint64_t (*trnm_worker_journal_file_release_fn)(
    trnm_worker_journal_file_owner *);
#endif
