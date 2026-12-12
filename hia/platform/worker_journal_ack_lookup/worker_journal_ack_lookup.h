#ifndef TRNM_WORKER_JOURNAL_ACK_LOOKUP_H
#define TRNM_WORKER_JOURNAL_ACK_LOOKUP_H
#include <stdint.h>
#include "../worker_journal_typed_read/worker_journal_typed_read.h"
#ifdef __cplusplus
extern "C" {
#endif
typedef struct trnm_worker_journal_ack_lookup_owner trnm_worker_journal_ack_lookup_owner;
/* All pointers denote live disjoint spans. Only this module releases its owner.
 * Complete read and typed decode happen before accepted-task filtering. An
 * error leaves out_owner unchanged and retains the typed reader error DTO.
 * Allocation/ABI failures use the existing high32 category 5/4 and phase 3.
 */
uint64_t trnm_worker_journal_ack_lookup_load_v1(
    const uint8_t *path, uint64_t path_length,
    trnm_worker_journal_ack_lookup_owner **out_owner,
    trnm_worker_journal_typed_read_error *error);
/* Immutable WJACKS01, LE count, then count sorted unsigned LE u64 task IDs.
 * Borrowed set view remains live until exclusive successful release.
 */
uint64_t trnm_worker_journal_ack_lookup_view_v1(
    const trnm_worker_journal_ack_lookup_owner *owner,
    const uint8_t **set, uint64_t *set_bytes);
/* out_present receives exactly 0 or 1 only on success. */
uint64_t trnm_worker_journal_ack_lookup_contains_v1(
    const trnm_worker_journal_ack_lookup_owner *owner,
    uint64_t task_id, uint64_t *out_present);
/* Complete original file-to-membership operation; no early matching shortcut. */
uint64_t trnm_worker_journal_ack_lookup_is_task_acked_v1(
    const uint8_t *path, uint64_t path_length, uint64_t task_id,
    uint64_t *out_present, trnm_worker_journal_typed_read_error *error);
/* Refused munmap leaves a live owner available for retry. */
uint64_t trnm_worker_journal_ack_lookup_release_v1(
    trnm_worker_journal_ack_lookup_owner *owner);
#ifdef __cplusplus
}
#endif
#endif
