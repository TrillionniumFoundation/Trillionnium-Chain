#ifndef TRNM_NODE_INIT_CLEANUP_V1_H
#define TRNM_NODE_INIT_CLEANUP_V1_H
#include <stddef.h>
#include <stdint.h>
/* Immutable NCL1 frame. Returns 0, errno 1..4095, 0x100000002 NUL path,
 * or 0x100000001 contract failure. Ordinary partial filesystem effects remain.
 * Linux x86-64 only; no borrowed descriptor is passed to this function. */
uint64_t trnm_node_init_cleanup_hia_v1(const uint8_t *frame, size_t frame_len);
#endif
