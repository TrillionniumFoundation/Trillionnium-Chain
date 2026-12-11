#ifndef TRNM_WORKER_JOURNAL_ACK_DECODE_H
#define TRNM_WORKER_JOURNAL_ACK_DECODE_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Private entry of this separately loaded HIA component.
 * All spans are valid, live, disjoint caller allocations.
 * Output capacity >= input_length + 1024, scratch capacity >= input_length.
 * Low 32 bits: function status. High 32 bits: compiler ABI status (must zero).
 * The complete encoded result begins with the 256-byte WJACKR01 header.
 */
uint64_t f0(const uint8_t *input, uint64_t input_length,
            uint8_t *output, uint64_t output_capacity,
            uint8_t *scratch, uint64_t scratch_capacity);
#ifdef __cplusplus
}
#endif
#endif
