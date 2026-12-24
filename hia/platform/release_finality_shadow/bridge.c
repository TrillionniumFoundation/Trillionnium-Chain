#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

enum { HEADER = 32, MAX_INPUT = 1048576, CAPSULE = 12978,
       WORK = 140800, FACTS = 402, INVALID = 101, SHORT = 102,
       NO_MEMORY = 103, BAD_HANDOFF = 104 };

typedef uint64_t native_unit(const uint8_t *, uint64_t, uint8_t *,
                            uint64_t, uint8_t *, uint64_t);
__attribute__((visibility("hidden")))
extern native_unit trnm_release_finality_shadow_prepare;
__attribute__((visibility("hidden")))
extern native_unit trnm_release_finality_shadow_result;

struct workspace {
    uint8_t capsule[CAPSULE];
    uint8_t facts[FACTS];
    uint8_t scratch[WORK];
    uint8_t input[];
};

static uint64_t read_le64(const uint8_t *p) {
    uint64_t value = 0;
    for (unsigned i = 0; i != 8; ++i) value |= (uint64_t)p[i] << (8 * i);
    return value;
}

static int disjoint(const void *input, size_t extent, const void *output) {
    uintptr_t a = (uintptr_t)input, b = (uintptr_t)output;
    if (extent > UINTPTR_MAX - a || FACTS > UINTPTR_MAX - b) return 0;
    return a + extent <= b || b + FACTS <= a;
}

__attribute__((visibility("default")))
uint64_t trnm_release_finality_shadow_v1(const uint8_t *input, uint64_t extent,
                                       uint8_t *output, uint64_t capacity) {
    if (!input || extent < HEADER || extent > MAX_INPUT) return INVALID;
    if (!output || capacity < FACTS) return SHORT;
    if (!disjoint(input, (size_t)extent, output)) return INVALID;
    struct workspace *w = calloc(1, sizeof(*w) + (size_t)extent);
    if (!w) return NO_MEMORY;
    memcpy(w->input, input, (size_t)extent);
    uint64_t status = trnm_release_finality_shadow_prepare(
        w->input, extent, w->capsule, CAPSULE, w->scratch, WORK);
    if (!status) {
        uint64_t n = read_le64(w->capsule);
        if (!n || n > CAPSULE - 8) status = BAD_HANDOFF;
        else status = trnm_release_finality_shadow_result(
            w->capsule + 8, n, w->facts, FACTS, w->scratch, WORK);
    }
    if (!status) memcpy(output, w->facts, FACTS);
    free(w);
    return status;
}
