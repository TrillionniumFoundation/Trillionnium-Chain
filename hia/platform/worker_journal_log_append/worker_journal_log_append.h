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
/* Borrowed typed fields: exactly 16 little-endian u64 words, 128 bytes.
 * [WJLFB01\0, 128, kind, timestamp_low, timestamp_high, task_id,
 *  commit_rc_u32, reveal_rc_u32, (pointer,length) * 4]. Event kind1 uses
 * run_id/event_type/status/reason_code; Progress kind2 uses run_id/state/note,
 * with both RC words and the final pointer/length pair zero. Event RC words
 * hold zero-extended i32 bit patterns. Empty required strings are valid.
 * All input spans are immutable, live and may overlap one another. The full
 * 96-byte output is disjoint from every nonempty input and from the frame.
 * Framing/alias rejection returns category4 low1 without changing the output.
 * Native code owns the private DTO allocation and calls the same v1 encoder
 * and append owner above. The timestamp is passed unchanged; no clock call is
 * added. Neither a journal cap nor file effects precede complete serialization.
 */
uint64_t trnm_worker_journal_append_log_borrowed_v1(
    const uint8_t *path, uint64_t path_length,
    const uint64_t fields[16], uint64_t fields_bytes,
    trnm_worker_journal_log_append_result *out);
#ifdef __cplusplus
}
#endif
#endif
