#ifndef TRNM_WORKER_JOURNAL_LOG_ENCODE_H
#define TRNM_WORKER_JOURNAL_LOG_ENCODE_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Private x86_64 SysV component; all spans must be live and disjoint.
 * WJLOGR01 input word 2: 1 WorkerEvent, 2 ProgressRecord, 3 SubmissionRecord.
 * Scratch >= 128 bytes. Success output: WJLOGJ01 + LE u64 JSON length + JSON.
 * No LF and no journal byte cap are introduced at this serialization stage.
 * Low return bits: 0 success, 100 short scratch, 101 short output,
 * 102 invalid private DTO, 103 encoded length overflow.
 * High 32 return bits are foreign ABI status and must be zero.
 * See abi.md for exact header, integer ranges and preservation.
 */
uint64_t f0(const unsigned char *input, size_t input_bytes,
            unsigned char *output, size_t output_capacity,
            unsigned char *scratch, size_t scratch_capacity);
#ifdef __cplusplus
}
#endif
#endif
