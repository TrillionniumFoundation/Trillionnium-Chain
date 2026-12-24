#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <sys/syscall.h>
#include <sys/types.h>

#if !defined(__linux__) || !defined(__x86_64__)
#error "marker open witness requires Linux x86-64"
#endif

_Static_assert(CHAR_BIT == 8, "byte width");
_Static_assert(sizeof(void *) == 8, "pointer width");
_Static_assert(sizeof(int) == 4, "descriptor width");
_Static_assert(sizeof(mode_t) == 4, "mode argument width");
_Static_assert(INT_MAX == 2147483647, "maximum descriptor");
_Static_assert(SYS_openat == 257, "openat syscall");
_Static_assert(SYS_close == 3, "close syscall");
_Static_assert(AT_FDCWD == -100, "relative pathname base");
_Static_assert(O_RDONLY == 0, "read-only access");
_Static_assert(O_ACCMODE == 3, "access-mode mask");
_Static_assert(O_NOFOLLOW == 131072, "no-follow flag");
_Static_assert(O_NONBLOCK == 2048, "nonblocking flag");
_Static_assert(O_CLOEXEC == 524288, "close-on-exec flag");
_Static_assert((O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC) == 657408, "open flags");
_Static_assert(O_LARGEFILE == 0, "native Linux x86-64 large-file flag");
_Static_assert(0666 == 438, "original unused creation mode");
_Static_assert(EINTR == 4, "interrupted errno");
_Static_assert(EBADF == 9, "closed descriptor errno");
_Static_assert(F_GETFD == 1 && F_GETFL == 3, "fd observation operations");
_Static_assert(FD_CLOEXEC == 1, "close-on-exec descriptor bit");

int main(void) {
    printf("{\"sys_openat\":%d,\"sys_close\":%d,\"at_fdcwd\":%d,"
           "\"flags\":%d,\"mode\":%d,\"eintr\":%d,\"fd_max\":%d}\n",
           SYS_openat, SYS_close, AT_FDCWD,
           O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC, 0666, EINTR, INT_MAX);
    return 0;
}
