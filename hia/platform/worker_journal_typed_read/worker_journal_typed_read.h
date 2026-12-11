#ifndef TRNM_WORKER_JOURNAL_TYPED_READ_H
#define TRNM_WORKER_JOURNAL_TYPED_READ_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
#define TRNM_JOURNAL_TYPED_KIND_ACK UINT64_C(1)
#define TRNM_JOURNAL_TYPED_KIND_INGRESS UINT64_C(2)
#define TRNM_JOURNAL_TYPED_BLOB_MAGIC UINT64_C(0x0031304452544a57)
#define TRNM_JOURNAL_TYPED_ERROR_MAGIC UINT64_C(0x0031524552544a57)
#define TRNM_JOURNAL_TYPED_HEADER_BYTES UINT64_C(160)
#define TRNM_JOURNAL_TYPED_INDEX_BYTES UINT64_C(40)
typedef struct trnm_worker_journal_typed_read_owner trnm_worker_journal_typed_read_owner;
/* First 160 immutable blob bytes: 20 LE u64 words. Only release may free them. */
typedef struct {
    uint64_t magic, blob_bytes, kind, record_count;
    uint64_t raw_bytes, physical_lines, index_offset, index_stride;
    uint64_t payload_offset, decoder_header_bytes, byte_limit, record_limit;
    uint64_t read_only, allocation_bytes, read_calls, metadata_length;
    uint64_t missing_path, reserved0, reserved1, reserved2;
} trnm_worker_journal_typed_read_snapshot;
/* Offsets are relative to the blob. Encoded starts follow align8(previous_end).
 * Length excludes zero padding and is <= raw_length + 2048.
 */
typedef struct {
    uint64_t physical_line, raw_offset, raw_length, encoded_offset, encoded_length;
} trnm_worker_journal_typed_read_index;
/* Full WJACKR01+arena or WJINGD01+WJINGE01 packet; borrowed until release. */
typedef struct {
    const uint8_t *encoded;
    uint64_t encoded_length, physical_line, raw_offset, raw_length;
} trnm_worker_journal_typed_read_record;
/* Outer context then the complete 256-byte decoder diagnostic.
 * Phase: 0 success, 1 reader, 2 typed decoder, 3 private invariant.
 * Unchanged caller path plus physical_line retains journal error context.
 * Inner JSON line/column stays in decoder_header. UTF8 length 0 means None.
 */
typedef struct {
    uint64_t magic, kind, phase, physical_line;
    uint64_t raw_offset, raw_length, utf8_valid_up_to, utf8_error_len;
    uint8_t decoder_header[256];
} trnm_worker_journal_typed_read_error;
/* Live disjoint spans. Raw Unix path; both writable outputs are required.
 * out_owner stays unchanged on refusal; initial ABI refusal changes no output.
 * Reader categories 1..6 pass through. Typed error high32=9, low32=decoder status.
 * Complete original reader admission precedes every typed decode.
 */
uint64_t trnm_worker_journal_typed_read_ack_v1(
    const uint8_t *path, uint64_t path_length,
    trnm_worker_journal_typed_read_owner **out_owner,
    trnm_worker_journal_typed_read_error *error);
uint64_t trnm_worker_journal_typed_read_ingress_v1(
    const uint8_t *path, uint64_t path_length,
    trnm_worker_journal_typed_read_owner **out_owner,
    trnm_worker_journal_typed_read_error *error);
/* Whole immutable blob independent of caller path and the source descriptor.
 * Writable outputs must not overlap the owner or one another.
 */
uint64_t trnm_worker_journal_typed_read_view_v1(
    const trnm_worker_journal_typed_read_owner *owner,
    const uint8_t **blob, uint64_t *blob_bytes);
uint64_t trnm_worker_journal_typed_read_snapshot_v1(
    const trnm_worker_journal_typed_read_owner *owner,
    trnm_worker_journal_typed_read_snapshot *snapshot);
uint64_t trnm_worker_journal_typed_read_record_v1(
    const trnm_worker_journal_typed_read_owner *owner, uint64_t index,
    trnm_worker_journal_typed_read_record *record);
/* Exclusive release. Refused munmap preserves the result for retry.
 * Successful release invalidates all blob/record views; snapshot scalar copies
 * remain inert observations.
 */
uint64_t trnm_worker_journal_typed_read_release_v1(
    trnm_worker_journal_typed_read_owner *owner);
#ifdef __cplusplus
}
static_assert(sizeof(trnm_worker_journal_typed_read_snapshot) == 160, "snapshot ABI");
static_assert(sizeof(trnm_worker_journal_typed_read_index) == 40, "index ABI");
static_assert(sizeof(trnm_worker_journal_typed_read_record) == 40, "record ABI");
static_assert(sizeof(trnm_worker_journal_typed_read_error) == 320, "error ABI");
#else
_Static_assert(sizeof(trnm_worker_journal_typed_read_snapshot) == 160, "snapshot ABI");
_Static_assert(sizeof(trnm_worker_journal_typed_read_index) == 40, "index ABI");
_Static_assert(sizeof(trnm_worker_journal_typed_read_record) == 40, "record ABI");
_Static_assert(sizeof(trnm_worker_journal_typed_read_error) == 320, "error ABI");
#endif
#endif
