#ifndef TRNM_WORKER_JOURNAL_INGRESS_SNAPSHOT_V2_H
#define TRNM_WORKER_JOURNAL_INGRESS_SNAPSHOT_V2_H
#include "../worker_journal_typed_read/worker_journal_typed_read.h"
#ifdef __cplusplus
extern "C" {
#endif
typedef struct trnm_worker_journal_ingress_snapshot_v2_owner trnm_worker_journal_ingress_snapshot_v2_owner;
typedef struct trnm_worker_journal_ingress_diagnostic_v2_owner trnm_worker_journal_ingress_diagnostic_v2_owner;
typedef struct {
    uint64_t physical_line, raw_offset, raw_length, raw_bytes;
} trnm_worker_journal_ingress_diagnostic_v2_context;
/* Outputs are live, required, disjoint, and unchanged unless published.
 * Success publishes only snapshot. A typed JSON failure (high32 == 9)
 * publishes only diagnostic. Reader/ABI/allocation failures publish neither.
 * error retains the original 320-byte shape with fresh WJISER2\0 magic.
 */
uint64_t trnm_worker_journal_ingress_snapshot_read_v2(
    const uint8_t *path, uint64_t path_length,
    trnm_worker_journal_ingress_snapshot_v2_owner **snapshot,
    trnm_worker_journal_typed_read_error *error,
    trnm_worker_journal_ingress_diagnostic_v2_owner **diagnostic);
uint64_t trnm_worker_journal_ingress_snapshot_view_v2(
    const trnm_worker_journal_ingress_snapshot_v2_owner *, const uint8_t **, uint64_t *);
uint64_t trnm_worker_journal_ingress_snapshot_metadata_v2(
    const trnm_worker_journal_ingress_snapshot_v2_owner *, trnm_worker_journal_typed_read_snapshot *);
uint64_t trnm_worker_journal_ingress_snapshot_record_v2(
    const trnm_worker_journal_ingress_snapshot_v2_owner *, uint64_t, trnm_worker_journal_typed_read_record *);
uint64_t trnm_worker_journal_ingress_snapshot_digest_v2(
    const trnm_worker_journal_ingress_snapshot_v2_owner *, uint8_t digest[32]);
uint64_t trnm_worker_journal_ingress_snapshot_release_v2(trnm_worker_journal_ingress_snapshot_v2_owner *);
/* Immutable WJIDG002 view: magic, total bytes, string-present (0/1),
 * decoded-string bytes; then the exact 256-byte WJINGD01 header followed by
 * the decoded string copied from the same failing decoder's live scratch.
 * Some("") has present=1 and bytes=0; no string has present=0 and bytes=0.
 * All borrowed views live until exclusive diagnostic_release succeeds.
 */
uint64_t trnm_worker_journal_ingress_snapshot_diagnostic_view_v2(
    const trnm_worker_journal_ingress_diagnostic_v2_owner *, const uint8_t **, uint64_t *);
uint64_t trnm_worker_journal_ingress_snapshot_diagnostic_context_v2(
    const trnm_worker_journal_ingress_diagnostic_v2_owner *, trnm_worker_journal_ingress_diagnostic_v2_context *);
/* Failed munmap preserves the live diagnostic for retry. */
uint64_t trnm_worker_journal_ingress_snapshot_diagnostic_release_v2(trnm_worker_journal_ingress_diagnostic_v2_owner *);
#ifdef __cplusplus
}
static_assert(sizeof(trnm_worker_journal_ingress_diagnostic_v2_context) == 32, "diagnostic context ABI");
#else
_Static_assert(sizeof(trnm_worker_journal_ingress_diagnostic_v2_context) == 32, "diagnostic context ABI");
#endif
#endif
