#ifndef TRNM_WORKER_JOURNAL_NEXT_TASK_H
#define TRNM_WORKER_JOURNAL_NEXT_TASK_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* GNU/Linux x86-64 System V callable ABI. All spans are borrowed for the
 * synchronous call, immutable except output/scratch, live and disjoint.
 * Raw Unix path bytes need not be UTF8. Embedded NUL follows the original
 * snapshot-lock path/parent/open ordering. The loaded image owns its shared
 * statx and entropy caches and must remain loaded for the process lifetime.
 */
typedef struct {
    uint64_t magic, value;
    uint64_t json_line, json_column, json_category, json_code;
    uint64_t unexpected_kind, unexpected_bits, token_begin, token_end;
} trnm_worker_journal_task_result;
/* Result is always initialized after valid ABI admission. Return0 means
 * success, with the durable new identity in value. On error value is0.
 * High32:1 std::io errno;2 rustix errno;3 original semantic reason;
 * 4 private ABI refusal(output unchanged);5 allocation errno;
 * 6 invalid native advance response;7 entropy OS;8 entropy internal;
 * 9 JSON error, with low32 json_code. Existing file/write reason codes keep
 * their meaning. New semantic13=state byte capacity;14=identity exhausted.
 * JSON category1=Syntax,2=Data,3=Eof; line/column use original byte positions.
 * Unexpected1=null,2=bool,3=u64,4=i64,5=f64 bits,6=string UTF8 byte length,
 * 7=sequence,8=map. Token offsets address the input before typed refusal.
 * Human diagnostic rendering, allocator strategy and panic/unwind equivalence
 * are not asserted by this numeric ABI. Actual original diagnostic text is
 * retained by the independent Rust oracle.
 */
uint64_t trnm_worker_journal_next_task_id_v1(
    const uint8_t *path, uint64_t path_length, trnm_worker_journal_task_result *out);
/* Independent diagnostic parser. The complete file transaction still enforces
 * metadata<=4096 and actual read<=4096 after a4097-byte limiting read.
 * This parser borrows scratch_length>=bytes_length; no artificial JSON depth
 * limit is imposed on IgnoredAny. It performs no filesystem calls/allocation.
 * On success value is the original last_task_id, without incrementing it.
 */
/* JSON semantics execute in genuine HIA; the native bridge owns only span
 * admission, a call-local 512-byte private context and the unchanged result ABI. */
uint64_t trnm_worker_state_parse_v1(
    const uint8_t *bytes, uint64_t bytes_length, trnm_worker_journal_task_result *out,
    uint8_t *scratch, uint64_t scratch_length);
#ifdef __cplusplus
}
#endif
#endif
