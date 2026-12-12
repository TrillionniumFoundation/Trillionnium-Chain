/* Qualification-only clock transport. It supplies explicit timespecs at the
 * real C ABI consumed by both products; no conversion or business result is
 * computed here. It is never linked into the runtime owner. */
#define _GNU_SOURCE
#include <errno.h>
#include <stdint.h>
#include <time.h>
#include <unistd.h>
#include <sys/syscall.h>

static _Thread_local uint64_t selected_mode, calls;
static _Thread_local int64_t selected_seconds, selected_nanoseconds;
static _Thread_local int selected_errno;

void trnm_clock_fixture_set(uint64_t mode, int64_t seconds, int64_t nanoseconds, int error) {
    selected_mode = mode;
    selected_seconds = seconds;
    selected_nanoseconds = nanoseconds;
    selected_errno = error;
    calls = 0;
}

uint64_t trnm_clock_fixture_calls(void) { return calls; }

int clock_gettime(clockid_t clock, struct timespec *result) {
    if (clock == CLOCK_REALTIME) {
        calls++;
        if (selected_mode == 1) {
            result->tv_sec = selected_seconds;
            result->tv_nsec = selected_nanoseconds;
            return 0;
        }
        if (selected_mode == 2) {
            errno = selected_errno;
            return -1;
        }
    }
    return (int)syscall(SYS_clock_gettime, clock, result);
}
