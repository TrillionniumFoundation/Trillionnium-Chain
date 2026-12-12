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
#ifdef __cplusplus
}
#endif
#endif
