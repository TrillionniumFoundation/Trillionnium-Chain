#ifndef TRNM_GENERATION_SQLITE_READBACK_OWNER_V9_H
#define TRNM_GENERATION_SQLITE_READBACK_OWNER_V9_H
#include <stdint.h>

/* Private additive byte ABI, not the existing Rust GenerationReadbackV2 ABI.
 * Input: GRP9 + expected journal[32] + configuration[100] + record[32]
 *        + path length LEu32 + 1..512 NUL-free path bytes (173..684 bytes).
 * Output: original GRB8 packet, 112 + LEu32(output + 4) bytes (720..6221).
 * The input and the possible output prefix must be disjoint. Output capacity
 * must be at least 720; an actual larger packet can still return 102.
 * Only return 0 publishes, after physical CLOSE and provider reset/free.
 * Every nonzero return leaves the full external output unchanged.
 */
uint64_t trnm_generation_sqlite_readback_owner_v9(
    const unsigned char *input, uint64_t input_length,
    unsigned char *output, uint64_t output_capacity);
#endif
