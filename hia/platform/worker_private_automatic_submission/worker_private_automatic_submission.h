#ifndef TRNM_WORKER_PRIVATE_AUTOMATIC_SUBMISSION_V1_H
#define TRNM_WORKER_PRIVATE_AUTOMATIC_SUBMISSION_V1_H
#include <stdint.h>
#include "../worker_private_manual_append/worker_private_manual_append.h"
#ifdef __cplusplus
extern "C" {
#endif
/* One combined owner image exports this entry and the unchanged manual API.
 * `context` MUST be obtained from that image's context getter. No second mutex
 * or file-metadata cache is instantiated by the automatic adapter.
 *
 * Request: WARPQ001, task u64 at8, worker/result/salt lengths at16/24/32,
 * zero history length at40, then exact worker/result/salt UTF-8 bytes at48.
 * The complete 48-byte header and exact extents are required; no trailing data.
 *
 * All spans are live, disjoint caller-owned allocations. Path/request remain
 * immutable throughout the call. Result is at least320 writable bytes.
 * Result's40 little-endian u64 words:
 * 0 WPAUTO01, 1 version1, 2 stage, 3 category, 4 detail,
 * 5 initial file bytes, 6 actual history bytes, 7 actual appended bytes,
 * 8 device, 9 inode, 10 actual File close, 11 actual parent close,
 * 12 mutex released, 13 file synced, 14 parent synced,
 * 15 selected branch (0 none,1 retained,2 new),
 * 16..23 exact64-byte returned salt ONLY on success; otherwise zero,
 * 24..31 complete clock result (allzero if clock was not called),
 * 32 UTF8 valid_up_to, 33 UTF8 error_len (0 denotes incomplete sequence),
 * 34 actual composed HIA status, 35..39 reservedzero.
 * Unattempted close is INT64_MIN. Negative close results remain recorded even
 * when the original operation ignores them; cleanup is not fabricated.
 *
 * Return=(category<<32)|detail. Categories:0 success,1 standardIO,2 rustixIO,
 * 3 domain,4 privateABI,5 allocation,6 clockOS,7 composition invariant.
 * Domain details:1 worker,2 result,3 proposed salt,4 privacy,5 capacity,
 * 6 incomplete history,7 UTF8,8 empty row,9 invalid JSON row,10 identity,
 * 11 tampered commitment,12 duplicate conflict,13 retained path replaced,
 * 14 commit path replaced. A clock refusal never returns a successful zero
 * timestamp. Allocator, panic, poisoning and unwind equivalence remain open.
 */
uint64_t trnm_worker_private_automatic_submission_v1(
    const void *context, const unsigned char *path, uint64_t path_bytes,
    const unsigned char *request, uint64_t request_bytes,
    unsigned char result[320]);
#ifdef __cplusplus
}
#endif
#endif
