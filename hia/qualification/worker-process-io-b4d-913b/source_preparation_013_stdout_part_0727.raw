#include <stddef.h>
#include <stdint.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <sys/syscall.h>
_Static_assert(sizeof(int) == 4 && sizeof(socklen_t) == 4, "C-int/socket length ABI");
_Static_assert(sizeof(time_t) == 8 && sizeof(suseconds_t) == 8, "LP64 timeval fields");
_Static_assert(sizeof(struct timeval) == 16 && offsetof(struct timeval, tv_sec) == 0 && offsetof(struct timeval, tv_usec) == 8, "timeval ABI");
_Static_assert(SOL_SOCKET == 1 && SO_RCVTIMEO == 20 && SO_SNDTIMEO == 21, "Linux socket timeout constants");
_Static_assert(SYS_setsockopt == 208, "Linux AArch64 syscall ABI");
