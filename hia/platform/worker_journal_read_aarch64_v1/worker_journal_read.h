#ifndef TRNM_WORKER_JOURNAL_READ_H
#define TRNM_WORKER_JOURNAL_READ_H
#include <stdint.h>
#include "../worker_journal_file_aarch64_v1/worker_journal_file.h"
/* Private Linux AArch64 AAPCS64 callable entries are in abi.json. Map the complete
 * image once per process: first57344 bytes RX, final4096 RW. Its exact embedded
 * journal_file owner shares one actual statx cache with these read operations.
 * File owners passed here must come from that embedded image's callable open.
 * All non-null pointers denote live accessible allocations; writable outputs
 * must not overlap inputs, other outputs, file owners, or immutable results.
 * Mutation/read/release access to each file owner is exclusive. Immutable
 * result views may be shared, but release requires exclusive ownership.
 */
typedef struct trnm_worker_journal_read_owner trnm_worker_journal_read_owner;
typedef struct {
    uint64_t valid_up_to;
    /* Zero means Rust Utf8Error::error_len()==None; otherwise Some(1..3). */
    uint64_t error_len;
} trnm_worker_journal_read_utf8_error;
typedef struct {
    uint64_t magic, allocation_bytes, data_offset, data_length, nonblank_rows;
    uint64_t read_calls, bytes_read, metadata_length, missing_path;
    uint64_t read_only, byte_limit, record_limit;
    int64_t source_fd;
    uint64_t reserved0, reserved1, reserved2;
} trnm_worker_journal_read_snapshot;
/* Status0 is success. Categories high32 retain journal_file1..5 meanings;
 * semantic low32 adds8 byte capacity,9 incomplete record,10 record capacity.
 * Category6 low32 zero is the original Utf8Error; only then is utf8_detail
 * written. Out_result is unchanged on every refusal. Detail is unchanged on
 * success and every non-UTF8 refusal. Both output pointers are required.
 */
typedef uint64_t (*trnm_worker_journal_read_raw_fn)(
    const uint8_t *path, uint64_t path_length,
    trnm_worker_journal_read_owner **out_result,
    trnm_worker_journal_read_utf8_error *utf8_detail);
typedef uint64_t (*trnm_worker_journal_read_locked_fn)(
    trnm_worker_journal_file_owner *file,
    trnm_worker_journal_read_owner **out_result,
    trnm_worker_journal_read_utf8_error *utf8_detail);
/* Direct borrowed Unix FD: preserves the original helper's complete File
 * domain, including descriptors not admitted through open_regular. This
 * never closes the descriptor. fd must be a live nonnegative int32 value.
 */
typedef uint64_t (*trnm_worker_journal_read_fd_fn)(
    int64_t fd, trnm_worker_journal_read_owner **out_result,
    trnm_worker_journal_read_utf8_error *utf8_detail);
/* read_raw copies raw Unix path bytes through the embedded open, acquires the
 * real shared lock, checks the named inode before/after reading, and drops the
 * file before returning independent result data. Only std::io NotFound from
 * open_regular becomes an empty success. It never creates parent directories.
 * read_locked/read_fd borrow a file, obtain actual metadata, seek zero and read
 * at most64MiB+1. It neither locks nor checks a path nor drops the caller's FD.
 * Actual seek/read offsets remain changed on semantic or I/O error as well.
 */
typedef uint64_t (*trnm_worker_journal_read_snapshot_fn)(
    const trnm_worker_journal_read_owner *, trnm_worker_journal_read_snapshot *);
typedef uint64_t (*trnm_worker_journal_read_view_fn)(
    const trnm_worker_journal_read_owner *, const uint8_t **data, uint64_t *length);
/* Views are immutable and invalidated by successful release. The source_fd
 * snapshot is historical observation, never retained authority; read_raw has
 * already dropped its FD. Read counters include actual EINTR retry syscalls.
 */
typedef uint64_t (*trnm_worker_journal_read_copy_chunk_fn)(
    const trnm_worker_journal_read_owner *, uint64_t offset,
    uint8_t *destination, uint64_t capacity, uint64_t *written);
/* Chunk copies min(capacity,length-offset). Offset==length and capacity0 are
 * valid. A null destination is valid only with capacity0. Invalid ABI leaves
 * destination and written untouched. No whole-journal harness cap is imposed.
 */
typedef uint64_t (*trnm_worker_journal_read_release_fn)(
    trnm_worker_journal_read_owner *);
/* Release only unmaps the result. A refused munmap preserves a valid result
 * for a later release attempt. Native mmap/mprotect and cleanup allocation
 * behavior, fixed read chunk sizing and Rust allocator/unwind are separate
 * boundaries; exact allocator or per-syscall-buffer parity is not claimed.
 */
#endif
