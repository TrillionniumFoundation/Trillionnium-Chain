/* Test only. Forward the complete call to the real HIA auth implementation.
 * Observe its work extent, and mark the private tail after a terminal return
 * so the caller's complete wipe is tested independently of the HIA wipe.
 * No signature, protocol, acceptance or ownership result is computed here. */
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>

uint32_t __real_trnm_pq_auth_private(const uint8_t *, uint64_t, uint8_t *,
                                   uint64_t, uint8_t *, uint64_t);
void *__wrap_calloc(size_t, size_t);
void __wrap_free(void *);

static uint64_t rows[128][8];
static uint64_t count, poison_enabled;
static const size_t marks[3] = {131328, 162047, 162055};

static uint64_t load64(const uint8_t *p) {
    uint64_t value = 0;
    for (unsigned i = 0; i < 8; ++i) value |= (uint64_t)p[i] << (8 * i);
    return value;
}

uint32_t __wrap_trnm_pq_auth_private(const uint8_t *input, uint64_t length,
                                   uint8_t *state, uint64_t state_length,
                                   uint8_t *work, uint64_t work_length) {
    if (count >= 128) abort();
    uint64_t *row = rows[count++];
    row[0] = length >= 9 ? input[8] : UINT64_MAX;
    row[1] = work_length;
    row[2] = state_length;
    if (row[0] != 9 && row[0] != 10) {
        for (uint64_t i = 0; i < work_length; ++i) if (work[i]) ++row[3];
    }
    uint32_t result = __real_trnm_pq_auth_private(input, length, state,
                                                state_length, work, work_length);
    row[4] = result;
    row[5] = result < UINT32_MAX - 4 && state_length >= 8216
        ? load64(state + 8192) : UINT64_MAX;
    if (row[5] != 256 && work_length == 162056) {
        for (size_t i = 131328; i < 162056; ++i) if (work[i]) ++row[6];
        if (poison_enabled) {
            for (unsigned i = 0; i < 3; ++i) work[marks[i]] = 0xa5;
            row[7] = 3;
        }
    }
    return result;
}

uint64_t trnm_pq24_extent_count(void) { return count; }

uint64_t trnm_pq24_extent_row(uint64_t index, uint64_t field) {
    return index < count && field < 8 ? rows[index][field] : UINT64_MAX;
}

void trnm_pq24_extent_poison(uint64_t enabled) { poison_enabled = enabled != 0; }

void trnm_pq24_extent_probe(uint64_t clear) {
    volatile uint8_t *raw = __wrap_calloc(1, 162056);
    if (!raw) abort();
    for (unsigned i = 0; i < 3; ++i) raw[marks[i]] = 0xa5;
    if (clear) for (size_t i = 0; i < 162056; ++i) raw[i] = 0;
    __wrap_free((void *)raw);
}
