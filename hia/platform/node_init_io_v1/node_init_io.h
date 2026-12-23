#ifndef TRNM_NODE_INIT_IO_V1_H
#define TRNM_NODE_INIT_IO_V1_H
#include <stddef.h>
#include <stdint.h>

#define TRNM_NODE_INIT_WRITE_ZERO_V1 UINT64_C(0x100000000)
#define TRNM_NODE_INIT_CONTRACT_FAILURE_V1 UINT64_C(0x100000001)

/* 0: success; 1..4095: Linux errno. No syscall error changes descriptor ownership. */
uint64_t trnm_node_init_write_sync_hia_v1(int32_t fd, const uint8_t *data, size_t length);
uint64_t trnm_node_init_read_prefix_hia_v1(int32_t fd, uint8_t *output, size_t limit,
                                       size_t *actual);
uint64_t trnm_node_init_sync_hia_v1(int32_t fd);

/* Private packed byte ABI: low 32 bits Core result; high 32 bits wrapper status.
 * Transport rejects any nonzero full envelope. This is not a plain C u32 call.
 */
uint64_t trnm_node_init_io_step_hia_v1(const uint8_t *input, size_t input_len,
                                    uint8_t *output, size_t output_len,
                                    uint8_t *scratch, size_t scratch_len);

/* Existing, unchanged pure HIA f0 encoder, exported under an explicit symbol.
 * Input: exactly 96 bytes (genesis, parameters, schema, each 32 opaque bytes).
 * Return: 234 on success; 0xfffffffe on shape/capacity refusal.
 */
uint32_t trnm_node_init_marker_encode_hia_v1(const uint8_t *input, size_t input_len,
                                          uint8_t *output, size_t output_len,
                                          uint8_t *scratch, size_t scratch_len);
#endif
