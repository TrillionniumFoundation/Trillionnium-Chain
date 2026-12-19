#ifndef TRNM_WORKER_PRIVATE_AUTOMATIC_SUBMISSION_V2_H
#define TRNM_WORKER_PRIVATE_AUTOMATIC_SUBMISSION_V2_H
#include <stdint.h>
#include "../worker_private_manual_submission/worker_private_manual_submission.h"
#ifdef __cplusplus
extern "C" {
#endif
/* The v2 entry runs the complete automatic operation in the same image as
 * both unchanged manual entries and the unchanged v1 automatic entry.
 * Obtain context from this image's trnm_worker_private_owner_context_v1.
 *
 * Request and all result fields 2..34 have the frozen v1 meaning. Request is
 * WARPQ001, task at8, worker/result/salt byte lengths at16/24/32, zero history
 * length at40, then the exact UTF-8 fields. All integer words are little-endian.
 * Request/path/result spans are live and disjoint for the entire call.
 *
 * Result is 320 bytes. Words0/1 are WPAUTO02/version2. Words35..38:
 * 35 owned diagnostic address, 36 mapping extent, 37 published byte count,
 * 38 WADOWN02 ownership tag. Word39 is reserved zero. They are all zero
 * except on category3/detail9 (the first JSON row decoder failure).
 *
 * That diagnostic is the actual first-failure output from the same genuine
 * HIA replay invocation, captured before history cleanup. It begins with the
 * 64-byte WARDS002 header described in worker_automatic_replay_diagnostic_v2.h,
 * followed by unchanged WJSUBD01 and its exact decoded string. The byte count
 * equals the header's published length; no second read or replay is performed.
 *
 * The owned span remains readable until release even after the journal path
 * is changed. It is immutable to the caller. Ownership is MOVE-ONLY: do not
 * copy the result, forge an address/extent, release concurrently, or use bytes
 * after release. Release before reusing the result in another operation.
 * No diagnostic allocation is retained for success or any other failure.
 *
 * Return/status categories, stage ordering, cleanup and salt rules are v1.
 * Diagnostic allocation/panic/unwind equivalence and production selection
 * remain separate gates; this ABI does not claim that they are closed.
 */
uint64_t trnm_worker_private_automatic_submission_v2(
    const void *context, const unsigned char *path, uint64_t path_bytes,
    const unsigned char *request, uint64_t request_bytes,
    unsigned char result[320]);

/* Unmaps the owned diagnostic and clears words35..38 only after successful
 * munmap. Returns0 for valid v2 results that own no diagnostic, including
 * repeated release. Invalid result metadata returns (4<<32)|3 without unmap;
 * an OS failure returns (1<<32)|errno and preserves the ownership fields.
 * The result must be a live320-byte record produced by this image, serialized
 * against its consumer. General arbitrary-pointer validation is not offered.
 */
uint64_t trnm_worker_private_automatic_diagnostic_release_v2(
    unsigned char result[320]);
#ifdef __cplusplus
}
#endif
#endif
