#ifndef TRNM_WORKER_JOURNAL_ACK_ENCODE_H
#define TRNM_WORKER_JOURNAL_ACK_ENCODE_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Private x86_64 SysV component entry. All spans must be live and disjoint.
 * Input is one complete successful WJACKR01 DTO packet.
 * Scratch is at least 128 bytes; output is 16 + exact JSON bytes on success.
 * Return low 32 bits: 0 success, 100 short scratch, 101 short output,
 * 102 invalid private DTO, 103 encoded length overflow.
 * Return high 32 bits: foreign ABI status, required to be zero.
 * Success output: WJACKJ01 + little-endian u64 JSON length + JSON, without LF.
 * See abi.md for admission, output preservation, and the Direct wrapper limit.
 */
uint64_t f0(const unsigned char *input, size_t input_bytes,
            unsigned char *output, size_t output_capacity,
            unsigned char *scratch, size_t scratch_capacity);
#ifdef __cplusplus
}
#endif
#endif
