#ifndef TRNM_WORKER_PRIVATE_MANUAL_SUBMISSION_V1_H
#define TRNM_WORKER_PRIVATE_MANUAL_SUBMISSION_V1_H
#include <stdint.h>
#include "../worker_private_manual_append/worker_private_manual_append.h"
#ifdef __cplusplus
extern "C" {
#endif
/* Request WPMREQ01, task u64, four u64 lengths (worker, commit hash, result
 * hash, salt), then those four exact UTF-8 spans, without padding/trailing data.
 * Arbitrary valid UTF-8 is admitted: empty, NUL, controls and non-hex strings
 * keep their original semantics. No 4096-byte worker or 64-byte hash limit.
 *
 * Context MUST be this final combined image's singleton getter result. It is
 * shared by typed manual, raw manual and automatic operations in that image.
 * All pointers are valid disjoint caller-owned allocations for the whole call.
 * The borrowed path/request are immutable. Result holds at least 256 bytes:
 * eight u64 words [WPMSUB01, version=1, phase, status, commit_command_bytes,
 * reveal_command_bytes, serialized_json_bytes, genuine_HIA_status], followed
 * by the exact 64-byte clock result then the exact 128-byte raw manual result.
 * Phase 1 admission,2 templates,3 clock,4 record,5 serialization,6 append,
 * 7 successful completion. Return equals the result status word.
 * Original domain/I/O failures propagate from the raw manual append unchanged.
 * (4<<32)|1 invalid context; (4<<32)|2 private input framing/UTF-8 refusal;
 * (5<<32)|errno private allocation; (6<<32)|errno actual clock refusal;
 * (7<<32)|1 internal composition refusal. No clock error becomes zero success.
 * Allocator, Rust panic/poison/unwind and whole Worker parity remain separate.
 */
uint64_t trnm_worker_private_manual_submission_v1(
    trnm_worker_private_owner_v1 *context,
    const unsigned char *path, uint64_t path_bytes,
    const unsigned char *request, uint64_t request_bytes,
    unsigned char result[256]);
#ifdef __cplusplus
}
#endif
#endif
