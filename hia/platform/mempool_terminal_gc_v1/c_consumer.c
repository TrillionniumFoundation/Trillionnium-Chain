#include "bridge.h"
#include <assert.h>
#include <stdio.h>

int main(void) {
    struct trnm_tgc_row rows[2] = {
        {199, 10, UINT64_MAX, UINT64_MAX, 0},
        {201, 10, UINT64_C(0x8000000000000000), UINT64_C(0x7fffffffffffffff), 0}
    };
    struct trnm_tgc_group groups[2] = {{1, 1, rows}, {2, 1, rows + 1}};
    struct trnm_tgc_request request = {10, 1, 300, 2, 600, 2, groups};
    struct trnm_tgc_decision result;
    memset(&result, 0xa5, sizeof(result));
    assert(trnm_tgc_decide(&request, &result) == 0);
    assert(result.eviction_count == 1 && result.indices[0] == 0);
    assert(result.kept_records == 1 && result.kept_bytes == 201);
    struct trnm_tgc_decision before = result;
    rows[0].state_nonce_error = 1;
    assert(trnm_tgc_decide(&request, &result) == 2);
    assert(memcmp(&result, &before, sizeof(result)) == 0);
    request.height = 11; /* An expired member never consults its nonce error. */
    assert(trnm_tgc_decide(&request, &result) == 0);
    request.groups = NULL;
    before = result;
    assert(trnm_tgc_decide(&request, &result) == TRNM_TGC_INVALID);
    assert(memcmp(&result, &before, sizeof(result)) == 0);

    struct trnm_tgc_row small = {1, 1, 0, 0, 1};
    struct trnm_tgc_group many[256];
    for (size_t k = 0; k < 256; ++k) many[k] = (struct trnm_tgc_group){2, 1, &small};
    request = (struct trnm_tgc_request){2, 16, 32768, 256, 32768, 256, many};
    assert(trnm_tgc_decide(&request, &result) == 0);
    assert(result.eviction_count == 256 && result.kept_records == 0 && result.kept_bytes == 0);
    for (size_t k = 0; k < 256; ++k) assert(result.indices[k] == k);
    puts("PASS_C_TYPED_TERMINAL_GC_CONSUMER");
    return 0;
}
