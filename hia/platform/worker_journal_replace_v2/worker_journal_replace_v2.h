#ifndef TRNM_WORKER_JOURNAL_REPLACE_V2_H
#define TRNM_WORKER_JOURNAL_REPLACE_V2_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef struct trnm_worker_journal_replace_utf8_owner_v2 trnm_worker_journal_replace_utf8_owner_v2;
typedef struct {
    uint64_t raw_bytes, valid_up_to, error_len;
    uint64_t read_calls, metadata_length, allocation_bytes;
} trnm_worker_journal_replace_utf8_context_v2_data;
/* All input and output spans are live and disjoint. Expected is 32 bytes,
 * diagnostic is 80 bytes; nonempty spans are non-null and lengths <=INT64_MAX.
 * Diagnostic magic is 0x00324c50524a5754; offsets/stages retain the v1 contract.
 * Only exact status (6 << 32) transfers a non-null owned immutable UTF-8 token.
 * All other valid calls leave *utf8_owner null. File, snapshot lock and temporary
 * encoding allocation are already released before a token is published.
 * The original read does no current-journal JSON decoding. Encoding precedes
 * filesystem effects. A writer error after rename never rolls back the file.
 */
uint64_t trnm_worker_journal_replace_v2(
    const unsigned char *path, uint64_t path_length,
    const unsigned char *typed_wire, uint64_t typed_wire_length,
    const unsigned char expected_digest[32], unsigned char diagnostic[80],
    trnm_worker_journal_replace_utf8_owner_v2 **utf8_owner);
/* Views remain live until successful release; no copying, mutation or reopen.
 * A failed release retains the same live token for retry. Do not release twice,
 * forge tokens or use any view after successful release. */
uint64_t trnm_worker_journal_replace_utf8_view_v2(
    const trnm_worker_journal_replace_utf8_owner_v2 *owner,
    const unsigned char **bytes, uint64_t *length);
uint64_t trnm_worker_journal_replace_utf8_context_v2(
    const trnm_worker_journal_replace_utf8_owner_v2 *owner,
    trnm_worker_journal_replace_utf8_context_v2_data *context);
uint64_t trnm_worker_journal_replace_utf8_release_v2(trnm_worker_journal_replace_utf8_owner_v2 *owner);
#ifdef __cplusplus
}
static_assert(sizeof(trnm_worker_journal_replace_utf8_context_v2_data) == 48, "UTF-8 context ABI");
#else
_Static_assert(sizeof(trnm_worker_journal_replace_utf8_context_v2_data) == 48, "UTF-8 context ABI");
#endif
#endif
