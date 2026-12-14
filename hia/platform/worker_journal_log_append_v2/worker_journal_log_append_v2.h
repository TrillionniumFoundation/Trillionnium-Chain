#ifndef TRNM_WORKER_JOURNAL_LOG_APPEND_V2_H
#define TRNM_WORKER_JOURNAL_LOG_APPEND_V2_H
#include <stddef.h>
#include <stdint.h>
#include "../worker_journal_append_v2/worker_journal_append_v2.h"
#ifdef __cplusplus
extern "C" {
#endif
/* GNU/Linux x86-64 SysV. The first five arguments retain the complete old
 * Event/Progress transaction. Result[12] is [WJLAP02\0, phase, json_bytes,
 * encoder_status, append_result[8]]. Phase 1 is serialization; phase 2 entered
 * append. append_result uses the shared WJAPP02\0 layout. A caller-supplied
 * timestamp is preserved in all 128 bits. These functions do not read a clock.
 *
 * All spans are live through the synchronous call. The 96-byte result and
 * eight-byte owner output are separate exclusive allocations disjoint from
 * each other and every input. Immutable input spans may overlap one another.
 * A valid call initializes *diagnostic_owner to NULL, then only an actual
 * UTF-8/history JSON rejection transfers the shared append-v2 same-read owner.
 * The existing view/context/release functions in worker_journal_append_v2.h
 * are the sole diagnostic API; no second image or cache is introduced here.
 * The caller keeps the one shared native image loaded until all loans end.
 *
 * Complete serialization precedes all journal filesystem effects/capacity
 * decisions. Existing late errors retain their partial effects; no rollback
 * or host retry is added. DTO/JSON temporary mappings are released before
 * return. Allocation, panic/unwind and cleanup-failure equivalence are not
 * implied by this separately versioned native ownership boundary.
 */
uint64_t trnm_worker_journal_log_append_event_v2(
    const uint8_t *path, uint64_t path_bytes,
    const uint8_t *record, uint64_t record_bytes,
    uint64_t result[12], void **diagnostic_owner);
uint64_t trnm_worker_journal_log_append_progress_v2(
    const uint8_t *path, uint64_t path_bytes,
    const uint8_t *record, uint64_t record_bytes,
    uint64_t result[12], void **diagnostic_owner);
/* WJLFB01\0 fields[16] remain exactly 128 bytes: magic, bytes, kind,
 * timestamp low/high, task_id, zero-extended i32 commit/reveal return codes,
 * four pointer/length pairs. Event kind1 uses run_id/event_type/status/reason;
 * Progress kind2 uses run_id/state/note, zero RCs and zero final pair.
 */
uint64_t trnm_worker_journal_append_log_borrowed_v2(
    const uint8_t *path, uint64_t path_bytes,
    const uint64_t fields[16], uint64_t fields_bytes,
    uint64_t result[12], void **diagnostic_owner);
#ifdef __cplusplus
}
#endif
#endif
