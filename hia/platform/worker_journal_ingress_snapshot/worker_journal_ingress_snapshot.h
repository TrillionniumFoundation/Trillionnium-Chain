#ifndef TRNM_WORKER_JOURNAL_INGRESS_SNAPSHOT_H
#define TRNM_WORKER_JOURNAL_INGRESS_SNAPSHOT_H
#include "../worker_journal_typed_read/worker_journal_typed_read.h"
#ifdef __cplusplus
extern "C" {
#endif
typedef struct trnm_worker_journal_ingress_snapshot_owner trnm_worker_journal_ingress_snapshot_owner;
/* Complete original read_raw -> decode<MessageIngressRecord> -> SHA256(raw).
 * All inputs and writable outputs are live and disjoint. A failed call leaves
 * out_owner unchanged. Only successful read from this API creates this owner.
 */
uint64_t trnm_worker_journal_ingress_snapshot_read_v1(
    const uint8_t *path, uint64_t path_length,
    trnm_worker_journal_ingress_snapshot_owner **out_owner,
    trnm_worker_journal_typed_read_error *error);
/* The immutable typed view preserves WJTRD01 layout and is accepted by the
 * genuine HIA ingress packer. Its byte extent excludes the private digest.
 */
uint64_t trnm_worker_journal_ingress_snapshot_view_v1(
    const trnm_worker_journal_ingress_snapshot_owner *owner,
    const uint8_t **blob, uint64_t *blob_bytes);
uint64_t trnm_worker_journal_ingress_snapshot_metadata_v1(
    const trnm_worker_journal_ingress_snapshot_owner *owner,
    trnm_worker_journal_typed_read_snapshot *metadata);
uint64_t trnm_worker_journal_ingress_snapshot_record_v1(
    const trnm_worker_journal_ingress_snapshot_owner *owner, uint64_t index,
    trnm_worker_journal_typed_read_record *record);
/* Copies SHA-256 of the exact raw bytes decoded during the successful read.
 * Does not reread the path, reencode records, or retain caller-owned storage.
 */
uint64_t trnm_worker_journal_ingress_snapshot_digest_v1(
    const trnm_worker_journal_ingress_snapshot_owner *owner, uint8_t digest[32]);
/* Exclusive release invalidates all borrowed views; digest/metadata copies
 * remain independent scalar observations. Failed munmap keeps the owner live.
 */
uint64_t trnm_worker_journal_ingress_snapshot_release_v1(
    trnm_worker_journal_ingress_snapshot_owner *owner);
#ifdef __cplusplus
}
#endif
#endif
