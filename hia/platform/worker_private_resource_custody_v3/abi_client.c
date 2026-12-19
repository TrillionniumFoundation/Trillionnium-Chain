#include "worker_private_resource_custody_v3.h"
#include <stddef.h>
#include <stdio.h>
#include <string.h>

#if defined(__cplusplus)
#define ASSERT_LAYOUT(test) static_assert(test, #test)
#else
#define ASSERT_LAYOUT(test) _Static_assert(test, #test)
#endif
ASSERT_LAYOUT(sizeof(trnm_worker_private_resource_release_observation_v3) == 64);
ASSERT_LAYOUT(offsetof(trnm_worker_private_resource_release_observation_v3, file_close_return) == 16);
ASSERT_LAYOUT(offsetof(trnm_worker_private_resource_release_observation_v3, mapping_release_return) == 56);

int main(void) {
    const uint64_t refusal = (UINT64_C(4) << 32) | 3;
    trnm_worker_private_resource_token_v3 *token = (trnm_worker_private_resource_token_v3 *)(uintptr_t)1;
    trnm_worker_private_resource_release_observation_v3 result, before;
    unsigned char metadata[144], unchanged[144];
    memset(&result, 0xa7, sizeof result);
    memcpy(&before, &result, sizeof result);
    memset(metadata, 0xa7, sizeof metadata);
    memcpy(unchanged, metadata, sizeof metadata);
    if (trnm_worker_private_resource_acquire_v3(NULL, (const unsigned char *)"unused", &token) != refusal || token != NULL) return 1;
    if (trnm_worker_private_resource_acquire_v3(trnm_worker_private_owner_context_v1(), (const unsigned char *)"unused", NULL) != refusal) return 2;
    if (trnm_worker_private_resource_release_v3(NULL, &result) != refusal || memcmp(&result, &before, sizeof result)) return 3;
    if (trnm_worker_private_resource_fd_v3(NULL) != -1) return 4;
    if (trnm_worker_private_resource_metadata_v3(NULL, metadata) != refusal || memcmp(metadata, unchanged, sizeof metadata)) return 5;
    if (trnm_worker_private_resource_context_state_v3(NULL) != UINT64_MAX) return 6;
    if (trnm_worker_private_resource_context_state_v3(trnm_worker_private_owner_context_v1()) != 0) return 7;
    puts("{\"status\":\"PASS\",\"controls\":7,\"resources_acquired\":false}");
    return 0;
}
