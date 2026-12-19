#ifndef TRNM_WORKER_JOURNAL_ACK_APPEND_V1_H
#define TRNM_WORKER_JOURNAL_ACK_APPEND_V1_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Borrowed raw Unix path and WJACKR01 DTO; timestamp words are replaced in a
 * private copy by the actual clock. Live pairwise-disjoint valid spans required.
 * Caller owns160 result bytes: [WJAAO01\0,phase,json_bytes,encoder_status,
 * clock_result[8],append_result[8]]. Phase0 framing,1 clock,2 encode,3 append.
 * Input bytes remain unchanged. Clock failure is explicit non-success and is
 * not panic/unwind equivalence. Initial pointer/extent refusal preserves output.
 */
uint64_t trnm_worker_journal_append_ack_v1(const unsigned char *path,uint64_t path_bytes,
    const unsigned char *record,uint64_t record_bytes,unsigned char result[160]);
/* Allocation-free caller framing: fields is18 little-endian u64 words:
 * [WJAFB01\0,144,task_id,(present,pointer,bytes)*5]. Triples describe status,
 * commit_tx_hash,reveal_tx_hash,reason_code,run_id. Status is always present;
 * absent optional triples are all zero. Present empty fields are distinct from
 * absence. Inputs are immutable valid spans and may overlap one another; result
 * is a disjoint valid160-byte output span. Invalid framing/output alias returns
 * (4<<32)|1 with result unchanged. On valid framing, clock precedes total-length
 * arithmetic, allocation, serialization and filesystem work. Pointer fields are
 * process-local addresses, never an interchange format. Existing v1 remains.
 */
uint64_t trnm_worker_journal_append_ack_borrowed_v1(const unsigned char *path,
    uint64_t path_bytes,const uint64_t fields[18],uint64_t fields_bytes,
    unsigned char result[160]);
#ifdef __cplusplus
}
#endif
#endif
