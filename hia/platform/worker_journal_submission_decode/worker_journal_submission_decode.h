#ifndef TRNM_WORKER_JOURNAL_SUBMISSION_DECODE_H
#define TRNM_WORKER_JOURNAL_SUBMISSION_DECODE_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Private x86_64 SysV entry. All spans must be live, caller-owned and disjoint.
 * Input is one JSON record in the original from_str domain.
 * Output capacity >= input_bytes + 1024; scratch_capacity >= input_bytes.
 * Return low 32 bits: 0 success, 100 short spans, 101 invalid UTF-8 str input,
 * otherwise the exact classified Serde diagnostic described in abi.md.
 * Return high 32 bits: foreign ABI status, required to be zero.
 * Success: WJLOGR01 kind 3, directly accepted by the worker log serializer.
 * Parse error: 256-byte WJSUBD01 diagnostic. Status 100/101 preserve both spans.
 * The success header word 5 is optional nonce presence, not a status field.
 */
uint64_t f0(const unsigned char *input, size_t input_bytes,
            unsigned char *output, size_t output_capacity,
            unsigned char *scratch, size_t scratch_capacity);
#ifdef __cplusplus
}
#endif
#endif
