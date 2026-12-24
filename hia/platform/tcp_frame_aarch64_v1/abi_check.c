/* Native Linux AArch64 LP64 interface used by the unchanged TCP transport. */
#include <stddef.h>
#include <stdint.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <asm/unistd.h>
#if !defined(__linux__) || !defined(__aarch64__)
#error Native Linux AArch64 is required
#endif
_Static_assert(__BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__, "little endian");
_Static_assert(sizeof(void *) == 8 && sizeof(long) == 8, "LP64");
_Static_assert(sizeof(struct timeval) == 16 && _Alignof(struct timeval) == 8, "timeval layout");
_Static_assert(offsetof(struct timeval, tv_sec) == 0 && offsetof(struct timeval, tv_usec) == 8, "timeval members");
_Static_assert(sizeof(socklen_t) == 4, "socklen_t");
_Static_assert(SOL_SOCKET == 1, "socket level");
_Static_assert(SO_RCVTIMEO == 20 && SO_SNDTIMEO == 21, "socket timeout options");
_Static_assert(MSG_NOSIGNAL == 16384, "send flags");
_Static_assert(__NR_setsockopt == 208 && __NR_recvfrom == 207 && __NR_sendto == 206, "native syscall numbers");
