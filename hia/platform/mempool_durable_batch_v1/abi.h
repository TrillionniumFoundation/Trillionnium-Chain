#ifndef TRNM_MEMPOOL_DURABLE_BATCH_V1_H
#define TRNM_MEMPOOL_DURABLE_BATCH_V1_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Synchronous borrowed disjoint spans. No allocation, I/O, global state or
 * retained pointers. All rejected calls preserve all three spans. Success
 * preserves input, scratch and the output suffix after header.output_bytes.
 * 0 success; 1 ABI header; 2 output capacity; 3 retained-source framing;
 * 4 POOL_BATCH_LIMIT; 5 POOL_BATCH_BINDING.
 * The caller retains actual Node state, admission, SQL and parent authority.
 */
uint32_t trnm_mempool_durable_batch_hia_v1(
    const uint8_t *input, size_t input_bytes,
    uint8_t *output, size_t output_bytes,
    uint8_t *scratch, size_t scratch_bytes);
#ifdef __cplusplus
}
#endif
#endif
