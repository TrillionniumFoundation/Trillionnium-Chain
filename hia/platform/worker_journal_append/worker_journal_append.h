#ifndef TRNM_WORKER_JOURNAL_APPEND_H
#define TRNM_WORKER_JOURNAL_APPEND_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* GNU/Linux x86-64 SysV. All pointers denote live, disjoint allocations.
 * Borrowed path bytes are raw Unix bytes. Proposed line bytes are UTF-8,
 * matching Rust's &str domain; their extent has no 64 MiB early limit.
 * The loaded native owner retains one shared file-image statx cache.
 * Keep the image loaded during calls. Calls retain one actual descriptor
 * and exclusive advisory lock through append, sync and named-file checks. */
typedef struct {
    uint64_t magic;
    uint64_t json_line, json_column, json_category, json_code, json_phase;
    uint64_t utf8_valid_up_to, utf8_error_len;
} trnm_worker_journal_append_result;
/* Return0 is success. High32 categories1..5 retain journal_file meanings;
 * 6 denotes reader Utf8Error;9 denotes JSON with low32 reason1..23.
 * Original semantic low32 adds8 byte cap,9 incomplete record,10 record cap,
 * 11 CR/LF in the proposed line,12 checked length overflow.
 * std::io low32 0x10000 is WriteZero; other std::io codes are OS errno.
 * JSON phase1 is proposed line; phase2 is an invalid history record.
 * JSON category1 Syntax,3 Eof; positions count input bytes.
 * Result is initialized after initial ABI admission and remains unchanged
 * on an initial ABI refusal. UTF8 detail is written only for reader Utf8Error.
 * Late I/O failures can leave a partial append, as in the original.
 * Allocation strategy, panic/unwind and diagnostic text rendering are
 * separate boundaries, not claimed by this numeric callable ABI. */
uint64_t trnm_worker_journal_append_v1(
    const uint8_t *path, uint64_t path_length,
    const uint8_t *line, uint64_t line_length,
    trnm_worker_journal_append_result *out);
#ifdef __cplusplus
}
#endif
#endif
