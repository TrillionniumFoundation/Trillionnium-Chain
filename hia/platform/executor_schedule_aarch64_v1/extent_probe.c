/* Real six-word ABI calls; complete valid scheduling is checked by the corpus. */
#include "abi.h"
#include <limits.h>
#include <stdio.h>
#include <string.h>
static uint8_t arena[192];
static unsigned cases;
static int one(const char *name, const uintptr_t pointers[3],
               const size_t lengths[3], uint32_t expected) {
    uint8_t before[sizeof arena];
    memcpy(before, arena, sizeof arena);
    uint32_t status = trnm_executor_schedule_aarch64_hia_v1(
        (const uint8_t *)pointers[0], lengths[0],
        (uint8_t *)pointers[1], lengths[1],
        (uint8_t *)pointers[2], lengths[2]);
    if (status != expected || memcmp(before, arena, sizeof arena) != 0) {
        fprintf(stderr, "case %u %s: status %u, expected %u; memory %s\n",
                cases + 1, name, status, expected,
                memcmp(before, arena, sizeof arena) == 0 ? "unchanged" : "changed");
        return 0;
    }
    ++cases;
    printf("case %02u %s status %u\n", cases, name, status);
    return 1;
}
int main(void) {
    if (CHAR_BIT != 8 || sizeof(size_t) != 8 || sizeof(uintptr_t) != 8 ||
        SIZE_MAX != UINT64_MAX || UINTPTR_MAX != UINT64_MAX) {
        fputs("LP64 AArch64 byte ABI required\n", stderr); return 2;
    }
    memset(arena, 0xa7, sizeof arena);
    const uintptr_t base = (uintptr_t)arena;
    for (size_t role = 0; role < 3; ++role) {
        uintptr_t p[3] = {0, 0, 0}; size_t n[3] = {0, 0, 0};
        p[role] = base; n[role] = (size_t)UINT64_C(0x8000000000000000);
        if (!one("extent", p, n, TRNM_EXECUTOR_SCHEDULE_AARCH64_ABI_EXTENT)) return 1;
    }
    for (size_t role = 0; role < 3; ++role) {
        uintptr_t p[3] = {0, 0, 0}; size_t n[3] = {0, 0, 0}; n[role] = 1;
        if (!one("nonempty-null", p, n, TRNM_EXECUTOR_SCHEDULE_AARCH64_ABI_NULL)) return 1;
    }
    for (size_t role = 0; role < 3; ++role) {
        uintptr_t p[3] = {0, 0, 0}; size_t n[3] = {0, 0, 0};
        p[role] = UINTPTR_MAX - 3; n[role] = 8;
        if (!one("address-wrap", p, n, TRNM_EXECUTOR_SCHEDULE_AARCH64_ABI_ADDRESS)) return 1;
    }
    const size_t ranges[5][4] = {
        {0, 32, 0, 32}, {0, 32, 16, 32}, {16, 32, 0, 32},
        {0, 64, 16, 8}, {16, 8, 0, 64}
    };
    for (size_t a = 0; a < 3; ++a) {
        for (size_t b = a + 1; b < 3; ++b) {
            for (size_t shape = 0; shape < 5; ++shape) {
                uintptr_t p[3] = {0, 0, 0}; size_t n[3] = {0, 0, 0};
                p[a] = base + ranges[shape][0]; n[a] = ranges[shape][1];
                p[b] = base + ranges[shape][2]; n[b] = ranges[shape][3];
                if (!one("overlap", p, n, TRNM_EXECUTOR_SCHEDULE_AARCH64_ABI_ALIAS)) return 1;
            }
        }
    }
    for (size_t a = 0; a < 3; ++a) {
        for (size_t b = a + 1; b < 3; ++b) {
            for (size_t direction = 0; direction < 2; ++direction) {
                uintptr_t p[3] = {0, 0, 0}; size_t n[3] = {0, 0, 0};
                p[a] = base + 8 * direction;
                p[b] = base + 8 * (1 - direction); n[a] = n[b] = 8;
                if (!one("adjacent", p, n, TRNM_EXECUTOR_SCHEDULE_AARCH64_FRAME)) return 1;
            }
        }
    }
    for (size_t role = 0; role < 3; ++role) {
        for (size_t dangling = 0; dangling < 2; ++dangling) {
            uintptr_t p[3] = {0, 0, 0}; size_t n[3] = {0, 0, 0};
            p[role] = dangling ? UINTPTR_MAX : 0;
            if (!one("empty", p, n, TRNM_EXECUTOR_SCHEDULE_AARCH64_FRAME)) return 1;
        }
    }
    for (size_t role = 0; role < 3; ++role) {
        uintptr_t p[3] = {0, 0, 0}; size_t n[3] = {0, 0, 0};
        n[role] = (size_t)INT64_MAX;
        p[role] = UINTPTR_MAX - (uintptr_t)n[role] + 1;
        if (!one("isize-max-address-check", p, n,
                 TRNM_EXECUTOR_SCHEDULE_AARCH64_ABI_ADDRESS)) return 1;
    }
    {
        const uintptr_t p[3] = {UINTPTR_MAX, UINTPTR_MAX - 1, 0};
        const size_t n[3] = {0, 0, 0};
        if (!one("all-empty", p, n, TRNM_EXECUTOR_SCHEDULE_AARCH64_FRAME)) return 1;
    }
    if (cases != 40 || fflush(stdout) != 0) return 2;
    puts("SCHEDULE_ACTUAL_SLICES_40_PASS");
    return fflush(stdout) == 0 ? 0 : 2;
}
