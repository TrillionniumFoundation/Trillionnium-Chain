#ifndef TRNM_WORKER_JOURNAL_APPEND_V2_H
#define TRNM_WORKER_JOURNAL_APPEND_V2_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Trusted in-process ABI. All input spans remain live and immutable through
 * the call; outputs are live, writable and disjoint from inputs/each other.
 * The caller exclusively owns each returned token, may borrow its view, and
 * releases it exactly once after all borrows end. Never copy/reuse a token.
 * UTF-8/history-JSON failures alone transfer a non-null diagnostic owner.
 * A failed checked release leaves that same token live for a later retry. */
uint64_t trnm_worker_journal_append_v2(const uint8_t *, size_t,
    const uint8_t *, size_t, uint64_t result[8], void **diagnostic_owner);
uint64_t trnm_worker_journal_append_diagnostic_view_v2(void *, const uint8_t **, size_t *);
/* Context: magic, kind, raw_bytes, view_offset, view_bytes, read_calls,
 * metadata_length, allocation_bytes, status, json_line, json_column,
 * json_category, json_reason, json_source, utf8_valid_up_to, utf8_error_len. */
uint64_t trnm_worker_journal_append_diagnostic_context_v2(void *, uint64_t context[16]);
uint64_t trnm_worker_journal_append_diagnostic_release_v2(void *);
#ifdef __cplusplus
}
#endif
#endif
