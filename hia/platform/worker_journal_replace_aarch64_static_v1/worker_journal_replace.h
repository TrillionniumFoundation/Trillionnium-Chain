#ifndef TRNM_WORKER_JOURNAL_REPLACE_V1_H
#define TRNM_WORKER_JOURNAL_REPLACE_V1_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Caller owns all disjoint live spans for this synchronous call. Expected
 * is32 bytes; result is80 writable bytes. Nonempty inputs are non-null and
 * lengths <=INT64_MAX. Path is raw Unix bytes. Typed wire is WJINGE01, per
 * journal_ingress_encode.md. No host serializer or journal proxy executes.
 * Result words: magic, encoded_bytes, current_bytes, utf8_valid_up_to,
 * utf8_error_len_or_zero, reached_stage. Final32 bytes are current SHA256
 * after stage4. Stages1 encode,2 snapshot lock,3 read,4 digest,5 atomic write,
 * 6 completed. A failure after rename does not roll back the replacement.
 * Return0 success. Inherited high32 categories preserve writer/lock/read
 * statuses. Semantic low15 stale,8 byte capacity,10 record capacity.
 * ABI category4 low1 invalid typed wire. Encoding precedes filesystem I/O.
 * Allocator/unwind and whole-worker parity remain separately unqualified.
 */
uint64_t trnm_worker_journal_replace_v1(
    const unsigned char *path, uint64_t path_length,
    const unsigned char *typed_wire, uint64_t typed_wire_length,
    const unsigned char expected_digest[32], unsigned char result[80]);
#ifdef __cplusplus
}
#endif
#endif
