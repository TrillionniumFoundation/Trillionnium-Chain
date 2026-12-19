#ifndef TRNM_GENERATION_WITNESS_BINDING_V15_H
#define TRNM_GENERATION_WITNESS_BINDING_V15_H
#include <stdint.h>

/* Actual exported symbol: f0. Three synchronous, nonaliasing borrowed ranges.
 * High 32 return bits are ABI status; low 32 bits are semantic status.
 * Output is exactly 8192 bytes, scratch exactly 131328 bytes. No owner handle
 * or authorization is produced; actual verifier and custody owners remain. */
typedef uint64_t (*trnm_generation_witness_binding_v15_fn)(
    const uint8_t *input, uint64_t input_bytes,
    uint8_t *output, uint64_t output_bytes,
    uint8_t *scratch, uint64_t scratch_bytes);

enum {
    TRNM_GWB_V15_OUTPUT_BYTES = 8192,
    TRNM_GWB_V15_SCRATCH_BYTES = 131328,
    TRNM_GWB_V15_CANONICAL_BYTES = 4071,
    TRNM_GWB_V15_SUCCESS = 0,
    TRNM_GWB_V15_WIRE = 100,
    TRNM_GWB_V15_CONTEXT = 101,
    TRNM_GWB_V15_WITNESS_DER = 102,
    TRNM_GWB_V15_WRITER_DER = 103,
    TRNM_GWB_V15_IDENTITY = 104,
    TRNM_GWB_V15_WRITER_PIN = 105,
    TRNM_GWB_V15_PRIMITIVE = 106,
    TRNM_GWB_V15_CAPACITY = 109
};
#endif
