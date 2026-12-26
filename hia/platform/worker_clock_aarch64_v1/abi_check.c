#include <stddef.h>
#include <stdint.h>
#include <time.h>
#include "../worker_clock/worker_clock.h"
_Static_assert(sizeof(void *) == 8 && sizeof(long) == 8, "LP64 clock ABI");
_Static_assert(sizeof(clockid_t) == 4 && sizeof(int) == 4, "libc argument and errno ABI");
_Static_assert(sizeof(time_t) == 8, "signed full-width seconds");
_Static_assert((time_t)-1 < (time_t)0, "signed epoch");
_Static_assert(sizeof(struct timespec) == 16 && _Alignof(struct timespec) == 8, "timespec layout");
_Static_assert(offsetof(struct timespec, tv_sec) == 0 && sizeof(((struct timespec *)0)->tv_sec) == 8, "seconds field");
_Static_assert(offsetof(struct timespec, tv_nsec) == 8 && sizeof(((struct timespec *)0)->tv_nsec) == 8, "nanoseconds field");
_Static_assert(CLOCK_REALTIME == 0, "original clock selector");
_Static_assert(__BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__, "frame byte order");
_Static_assert(sizeof(uint64_t[8]) == 64, "original clock result frame");
