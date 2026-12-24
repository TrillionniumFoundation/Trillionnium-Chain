/* Qualification-only libc transport for actual ordinary Worker test ELFs.
 * A fixed 32-byte request supplies an explicit timespec or errno. No epoch or
 * millisecond calculation occurs here. This DSO is never a product input. */
#define _GNU_SOURCE
#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

static uint64_t mode, seconds, nanoseconds, error_number;
static _Atomic uint64_t calls;

static unsigned nibble(char c) {
    if (c >= '0' && c <= '9') return (unsigned)(c - '0');
    if (c >= 'a' && c <= 'f') return (unsigned)(c - 'a' + 10);
    _exit(117);
}

__attribute__((constructor)) static void initialize(void) {
    const char *text = getenv("TRNM_WORKER_CLOCK_VECTOR");
    const char *observe = getenv("TRNM_WORKER_CLOCK_OBSERVE");
    if (!text || !observe || strcmp(observe, "1") || strlen(text) != 64) _exit(118);
    uint64_t words[4] = {0};
    for (unsigned index = 0; index < 32; index++) {
        unsigned byte = 16 * nibble(text[index * 2]) + nibble(text[index * 2 + 1]);
        words[index / 8] |= (uint64_t)byte << ((index % 8) * 8);
    }
    mode = words[0]; seconds = words[1]; nanoseconds = words[2]; error_number = words[3];
    if (mode != 1 && mode != 2) _exit(119);
}

__attribute__((destructor)) static void report(void) {
    (void)fprintf(stderr, "TRNM_WORKER_CLOCK_CALLS=%" PRIu64 "\n", atomic_load(&calls));
}

int clock_gettime(clockid_t clock, struct timespec *result) {
    if (clock == CLOCK_REALTIME) {
        atomic_fetch_add(&calls, 1);
        if (mode == 2) { errno = (int)(uint32_t)error_number; return -1; }
        result->tv_sec = (int64_t)seconds;
        result->tv_nsec = (int64_t)nanoseconds;
        return 0;
    }
    return (int)syscall(SYS_clock_gettime, clock, result);
}
