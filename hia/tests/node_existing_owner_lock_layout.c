#define _GNU_SOURCE 1

#if !defined(__linux__) || !defined(__x86_64__)
#error "owner-lock witness requires Linux x86-64"
#endif

/* Read Linux UAPI constants before libc defines __GLIBC__. */
#if TRNM_EXISTING_OWNER_LOCK_KERNEL_ABI
#include <linux/stat.h>
#include <linux/fcntl.h>
#define HEADER_FAMILY "kernel"
#else
#include <sys/stat.h>
#include <fcntl.h>
#include <sys/file.h>
#define HEADER_FAMILY "glibc"
#endif

#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <asm/unistd_64.h>

_Static_assert(CHAR_BIT == 8, "byte width");
_Static_assert(sizeof(void *) == 8 && sizeof(long) == 8, "native LP64 ABI");
_Static_assert(sizeof(int) == 4 && sizeof(unsigned int) == 4, "descriptor and mode word width");
_Static_assert(INT_MAX == 2147483647, "maximum descriptor");
_Static_assert(__NR_openat == 257 && __NR_flock == 73 && __NR_close == 3, "syscall numbers");
_Static_assert(AT_FDCWD == -100, "relative pathname base");
_Static_assert(O_RDWR == 2 && O_ACCMODE == 3, "read-write access");
_Static_assert(O_CREAT == 64, "create flag");
_Static_assert(((O_RDWR | O_NOFOLLOW | O_CLOEXEC) & O_CREAT) == 0, "existing-only never creates");
_Static_assert(O_NOFOLLOW == 131072 && O_CLOEXEC == 524288, "no-follow and close-on-exec flags");
_Static_assert((O_RDWR | O_NOFOLLOW | O_CLOEXEC) == 655362, "existing-only owner open flags");
_Static_assert((S_IRUSR | S_IWUSR) == 384, "ignored mode argument without O_CREAT");
_Static_assert(LOCK_EX == 2 && LOCK_NB == 4 && (LOCK_EX | LOCK_NB) == 6, "one nonblocking exclusive flock");
_Static_assert(EINTR == 4 && EBADF == 9, "open retry and closed descriptor errno");
_Static_assert(EWOULDBLOCK == EAGAIN && EAGAIN == 11, "contention errno");
_Static_assert(F_GETFD == 1 && F_GETFL == 3 && FD_CLOEXEC == 1, "descriptor observation constants");

#if !TRNM_EXISTING_OWNER_LOCK_KERNEL_ABI
_Static_assert(sizeof(mode_t) == 4, "libc mode argument width");
_Static_assert(O_LARGEFILE == 0, "native glibc open64 adds no large-file bit");
#endif

int main(void) {
    printf("{\"schema\":\"trnm.node-existing-owner-lock.posix-abi-witness.v1\","
           "\"header_family\":\"%s\",\"sys_openat\":%d,\"sys_flock\":%d,\"sys_close\":%d,"
           "\"at_fdcwd\":%d,\"open_flags\":%d,\"mode\":%u,\"flock_flags\":%d,"
           "\"eintr\":%d,\"busy_errno\":%d,\"fd_max\":%d}\n",
           HEADER_FAMILY, __NR_openat, __NR_flock, __NR_close, AT_FDCWD,
           O_RDWR | O_NOFOLLOW | O_CLOEXEC, (unsigned)(S_IRUSR | S_IWUSR),
           LOCK_EX | LOCK_NB, EINTR, EWOULDBLOCK, INT_MAX);
    return 0;
}
