#ifndef TRNM_NODE_DIRECTORY_SYNC_H
#define TRNM_NODE_DIRECTORY_SYNC_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* NDS1 frame is immutable; the HIA owner opens, syncs and closes its own fd. */
uint64_t trnm_node_directory_sync_hia_v1(const uint8_t *frame, size_t frame_len);
#ifdef __cplusplus
}
#endif
#endif
