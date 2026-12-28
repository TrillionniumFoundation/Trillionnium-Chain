#include "bridge.h"
#include <assert.h>
#include <stdio.h>

extern void trnm_tgc_fault_config(uint64_t, uint32_t);

int main(void) {
    const struct trnm_tgc_row row = {199, 10, 1, 1, 0};
    const struct trnm_tgc_group group = {1, 1, &row};
    const struct trnm_tgc_request request = {10, 1, 199, 2, 999, 1, &group};
    const uint64_t statuses[] = {0, 2, 3, 4, TRNM_TGC_INVALID, TRNM_TGC_SHORT, 1, 5, 12345
#ifdef TRNM_TGC_DIRECT_TEST_ABI
        , UINT64_C(1) << 32
#endif
    };
    unsigned checked = 0;
    for (size_t k = 0; k < sizeof(statuses) / sizeof(statuses[0]); ++k) {
        for (uint32_t fault = 0; fault <= 4; ++fault) {
            struct trnm_tgc_decision destination;
            memset(&destination, 0xa5, sizeof(destination));
            const struct trnm_tgc_decision before = destination;
            trnm_tgc_fault_config(statuses[k], fault);
            uint32_t expected = TRNM_TGC_NATIVE_PROTOCOL;
            if (fault == 0) {
                if (statuses[k] >> 32) expected = TRNM_TGC_NATIVE_ABI;
                else if (k < 6) expected = (uint32_t)statuses[k];
            }
            assert(trnm_tgc_decide(&request, &destination) == expected);
            if (expected) assert(memcmp(&destination, &before, sizeof(before)) == 0);
            else assert(destination.eviction_count == 0 && destination.kept_records == 1 &&
                        destination.kept_bytes == 199);
            ++checked;
        }
    }
    printf("PASS_C_TYPED_TERMINAL_GC_FAULTS cases=%u\n", checked);
    return 0;
}
