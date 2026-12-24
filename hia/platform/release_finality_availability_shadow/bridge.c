#include <stdint.h>
#include <stdlib.h>
#include <string.h>

enum { MIN_INPUT = 32, MAX_INPUT = 1048576, WORK = 140800,
       PACKED = 6904, UNKNOWN = 3 };

typedef uint64_t unit(const uint8_t *, uint64_t, uint8_t *,
                      uint64_t, uint8_t *, uint64_t);
__attribute__((visibility("hidden"))) extern unit trnm_availability_load;
__attribute__((visibility("hidden"))) extern unit trnm_availability_prepare;
__attribute__((visibility("hidden"))) extern unit trnm_availability_refuse;

struct workspace {
    uint8_t scratch[WORK];
    uint8_t packed[PACKED];
    uint8_t unused[1];
    uint8_t raw[];
};

__attribute__((visibility("default")))
uint64_t trnm_availability_shadow_v1(const uint8_t *input, uint64_t extent,
                                     uint8_t *unused, uint64_t unused_n) {
    (void)unused;
    (void)unused_n;
    if (!input || extent < MIN_INPUT || extent > MAX_INPUT) return UNKNOWN;
    struct workspace *w = calloc(1, sizeof(*w) + (size_t)extent);
    if (!w) return UNKNOWN;
    memcpy(w->raw, input, (size_t)extent);
    uint64_t rc = trnm_availability_load(w->raw, extent, w->unused, 0, w->scratch, WORK);
    if (!rc) rc = trnm_availability_prepare(w->raw, extent, w->packed, PACKED, w->scratch, WORK);
    if (!rc) {
        uint64_t n = 0;
        for (unsigned i = 0; i != 8; ++i) n |= (uint64_t)w->packed[i] << (8 * i);
        if (!n || n > PACKED - 8) rc = UNKNOWN;
        else rc = trnm_availability_refuse(w->packed + 8, n, w->unused, 0, w->scratch, WORK);
    }
    free(w);
    return rc;
}
