#ifndef TRNM_WORKER_JOURNAL_LOG_APPEND_H
#define TRNM_WORKER_JOURNAL_LOG_APPEND_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Private GNU/Linux x86-64 SysV component. All declared spans denote live,
 * disjoint caller-owned allocations. Keep the shared native product loaded
 * during each call. Paths are raw Unix bytes; record bytes follow the existing
 * WJLOGR01 encoder DTO. The event entry accepts only kind1, progress only kind2.
 * Complete serialization precedes every filesystem operation and journal cap.
 * No caller-side journal byte cap or reduced foreign buffer limit is imposed.
 */
typedef struct {
    uint64_t magic;          /* WJLAP01\0 */
    uint64_t phase;          /* 1 serialization; 2 ordinary append entered */
    uint64_t json_bytes;     /* complete serialized size, zero until emitted */
    uint64_t encoder_status; /* genuine encoder status on serialization refusal */
    uint64_t append_result[8]; /* unchanged WJAPP01\0 diagnostic, or all zero */
} trnm_worker_journal_log_append_result;
/* Return0 means success. Once append is entered, its complete numeric status
 * and 64-byte result are forwarded without translation. Category10 low102 is
 * invalid private DTO/type/UTF-8; low103 is genuine encoded-length overflow.
 * Category4 low1 is initial ABI refusal (result unchanged), low2 a composition
 * invariant failure. Category5 is an mmap errno, or low12 a native capacity
 * boundary. Allocation and Rust panic/unwind equivalence are separate limits.
 * Original late append errors may leave partial file effects; no rollback is
 * introduced. Temporary serialization storage is released before return.
 */
uint64_t trnm_worker_journal_log_append_event_v1(
    const uint8_t *path, uint64_t path_length,
    const uint8_t *record, uint64_t record_length,
    trnm_worker_journal_log_append_result *out);
uint64_t trnm_worker_journal_log_append_progress_v1(
    const uint8_t *path, uint64_t path_length,
    const uint8_t *record, uint64_t record_length,
    trnm_worker_journal_log_append_result *out);
#ifdef __cplusplus
}
#endif
#endif
