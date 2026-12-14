#ifndef TRNM_WORKER_JOURNAL_ACK_LOOKUP_V2_H
#define TRNM_WORKER_JOURNAL_ACK_LOOKUP_V2_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

typedef struct trnm_worker_journal_ack_lookup_owner_v2 trnm_worker_journal_ack_lookup_owner_v2;
typedef struct trnm_worker_journal_ack_lookup_diagnostic_v2 trnm_worker_journal_ack_lookup_diagnostic_v2;

/* All input/output spans are live, independent and disjoint. Only a matching
 * successful release consumes an exclusive owner. These are not arbitrary
 * pointer admission APIs. Caller path bytes remain unchanged.
 *
 * The exact 320-byte diagnostic layout is retained:
 * [WJTRER2\0, Ack kind=1, phase(0/1/2/3), physical_line, raw_offset,
 *  raw_line_bytes, utf8_valid_up_to, utf8_error_len, decoder[32]].
 * Phase 1 is original reader failure; phase 2 is original Ack typed failure;
 * phase 3 is a distinct native/protocol/resource failure. A valid call sets
 * out_failure to NULL before its read. Exactly UTF8 status (6<<32), or typed
 * JSON status (9<<32)|reason, transfers a sealed independent failure owner.
 * Any failure leaves out_set/out_present unchanged.
 */
uint64_t trnm_worker_journal_ack_lookup_load_v2(
    const uint8_t *path, uint64_t path_bytes,
    trnm_worker_journal_ack_lookup_owner_v2 **out_set,
    uint64_t diagnostic[40],
    trnm_worker_journal_ack_lookup_diagnostic_v2 **out_failure);

/* Borrowed immutable WJACKS01, LE u64 count, then sorted unique LE u64 IDs.
 * The successful WJTRD01/WJACKR01/WJACKS01 business wire formats are unchanged.
 * Every input Ack record is fully decoded before accepted filtering.
 */
uint64_t trnm_worker_journal_ack_lookup_view_v2(
    const trnm_worker_journal_ack_lookup_owner_v2 *owner,
    const uint8_t **wire, uint64_t *wire_bytes);
uint64_t trnm_worker_journal_ack_lookup_contains_v2(
    const trnm_worker_journal_ack_lookup_owner_v2 *owner,
    uint64_t task_id, uint64_t *out_present);
uint64_t trnm_worker_journal_ack_lookup_release_v2(
    trnm_worker_journal_ack_lookup_owner_v2 *owner);

/* Performs the complete new read, typed decode, projection and membership.
 * It never substitutes a previously cached set. out_present becomes 0 or 1
 * only after the complete successful operation and private cleanup.
 */
uint64_t trnm_worker_journal_ack_lookup_is_task_acked_v2(
    const uint8_t *path, uint64_t path_bytes, uint64_t task_id,
    uint64_t *out_present, uint64_t diagnostic[40],
    trnm_worker_journal_ack_lookup_diagnostic_v2 **out_failure);

/* A UTF8 view is the entire same-read raw buffer. A JSON view is exactly the
 * failed original str::lines row, without trimming or a later filesystem read.
 * The source File and private typed/workspace allocations are already gone.
 */
uint64_t trnm_worker_journal_ack_lookup_diagnostic_view_v2(
    const trnm_worker_journal_ack_lookup_diagnostic_v2 *owner,
    const uint8_t **bytes, uint64_t *length);

/* Exact 16-u64 immutable context (128 bytes), in this order:
 * magic WJALD02\0; kind 1=UTF8/2=Ack JSON; original_raw_bytes; view_offset;
 * view_bytes; original_read_calls; original_metadata_length; allocation_bytes;
 * original_status; physical_line; decoder_json_line; decoder_json_column;
 * decoder_category; decoder_reason; utf8_valid_up_to; utf8_error_len.
 * UTF8 uses offset=0/full raw size and zero JSON fields. JSON uses zero UTF8
 * fields and the unchanged original typed decoder's category/reason values.
 */
uint64_t trnm_worker_journal_ack_lookup_diagnostic_context_v2(
    const trnm_worker_journal_ack_lookup_diagnostic_v2 *owner,
    uint64_t context[16]);

/* One checked munmap of the actual WJRAW003 allocation. A failed release
 * leaves the token live for a checked retry. No header is invalidated first.
 */
uint64_t trnm_worker_journal_ack_lookup_diagnostic_release_v2(
    trnm_worker_journal_ack_lookup_diagnostic_v2 *owner);

#ifdef __cplusplus
}
#endif
#endif
