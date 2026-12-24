#ifndef TRNM_WORKER_JOURNAL_INGRESS_SNAPSHOT_V3_H
#define TRNM_WORKER_JOURNAL_INGRESS_SNAPSHOT_V3_H
#include "../worker_journal_typed_read/worker_journal_typed_read.h"
#ifdef __cplusplus
extern "C" {
#endif
typedef struct trnm_worker_journal_ingress_snapshot_v3_owner trnm_worker_journal_ingress_snapshot_v3_owner;
typedef struct trnm_worker_journal_ingress_utf8_v3_owner trnm_worker_journal_ingress_utf8_v3_owner;
typedef struct {
    uint64_t raw_bytes, valid_up_to, error_len, read_calls, metadata_length, allocation_bytes;
} trnm_worker_journal_ingress_utf8_v3_context;
typedef struct trnm_worker_journal_ingress_diagnostic_v3_owner trnm_worker_journal_ingress_diagnostic_v3_owner;
typedef struct {
    uint64_t physical_line, raw_offset, raw_length, raw_bytes;
} trnm_worker_journal_ingress_diagnostic_v3_context;
/* Outputs are live, required, disjoint, and unchanged unless published.
 * Success publishes only snapshot. A typed JSON failure (high32 == 9)
 * publishes only diagnostic. Original UTF-8 failure (status == 6<<32)
 * publishes only utf8. All other failures publish none of these owners.
 * error retains the original 320-byte shape with fresh WJISER3\0 magic.
 */
uint64_t trnm_worker_journal_ingress_snapshot_read_v3(
    const uint8_t *path, uint64_t path_length,
    trnm_worker_journal_ingress_snapshot_v3_owner **snapshot,
    trnm_worker_journal_typed_read_error *error,
    trnm_worker_journal_ingress_diagnostic_v3_owner **diagnostic,
    struct trnm_worker_journal_ingress_utf8_v3_owner **utf8);
uint64_t trnm_worker_journal_ingress_snapshot_view_v3(
    const trnm_worker_journal_ingress_snapshot_v3_owner *, const uint8_t **, uint64_t *);
uint64_t trnm_worker_journal_ingress_snapshot_metadata_v3(
    const trnm_worker_journal_ingress_snapshot_v3_owner *, trnm_worker_journal_typed_read_snapshot *);
uint64_t trnm_worker_journal_ingress_snapshot_record_v3(
    const trnm_worker_journal_ingress_snapshot_v3_owner *, uint64_t, trnm_worker_journal_typed_read_record *);
uint64_t trnm_worker_journal_ingress_snapshot_digest_v3(
    const trnm_worker_journal_ingress_snapshot_v3_owner *, uint8_t digest[32]);
uint64_t trnm_worker_journal_ingress_snapshot_release_v3(trnm_worker_journal_ingress_snapshot_v3_owner *);
/* Immutable WJIDG002 view: magic, total bytes, string-present (0/1),
 * decoded-string bytes; then the exact 256-byte WJINGD01 header followed by
 * the decoded string copied from the same failing decoder's live scratch.
 * Some("") has present=1 and bytes=0; no string has present=0 and bytes=0.
 * All borrowed views live until exclusive diagnostic_release succeeds.
 */
uint64_t trnm_worker_journal_ingress_snapshot_diagnostic_view_v3(
    const trnm_worker_journal_ingress_diagnostic_v3_owner *, const uint8_t **, uint64_t *);
uint64_t trnm_worker_journal_ingress_snapshot_diagnostic_context_v3(
    const trnm_worker_journal_ingress_diagnostic_v3_owner *, trnm_worker_journal_ingress_diagnostic_v3_context *);
/* Failed munmap preserves the live diagnostic for retry. */
uint64_t trnm_worker_journal_ingress_snapshot_diagnostic_release_v3(trnm_worker_journal_ingress_diagnostic_v3_owner *);
/* The UTF-8 owner contains the actual same-read raw mmap. The actual File
 * was dropped before publication. No path is retained and no read is repeated.
 * error_len is Some(1..3); the preceding final-LF check excludes None.
 * Views live until exclusive release succeeds; a failed release preserves it.
 */
uint64_t trnm_worker_journal_ingress_snapshot_utf8_view_v3(
    const trnm_worker_journal_ingress_utf8_v3_owner *, const uint8_t **, uint64_t *);
uint64_t trnm_worker_journal_ingress_snapshot_utf8_context_v3(
    const trnm_worker_journal_ingress_utf8_v3_owner *, trnm_worker_journal_ingress_utf8_v3_context *);
uint64_t trnm_worker_journal_ingress_snapshot_utf8_release_v3(trnm_worker_journal_ingress_utf8_v3_owner *);
#ifdef __cplusplus
}
static_assert(sizeof(trnm_worker_journal_ingress_utf8_v3_context) == 48, "UTF-8 context ABI");
static_assert(sizeof(trnm_worker_journal_ingress_diagnostic_v3_context) == 32, "diagnostic context ABI");
#else
_Static_assert(sizeof(trnm_worker_journal_ingress_utf8_v3_context) == 48, "UTF-8 context ABI");
_Static_assert(sizeof(trnm_worker_journal_ingress_diagnostic_v3_context) == 32, "diagnostic context ABI");
#endif
#endif
