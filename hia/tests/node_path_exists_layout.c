#define _GNU_SOURCE 1

#if !defined(__linux__) || !defined(__x86_64__)
#error "path-exists witness requires Linux x86-64"
#endif

#if TRNM_PATH_EXISTS_KERNEL_LAYOUT
#include <asm/stat.h>
#include <linux/stat.h>
#include <linux/fcntl.h>
#define LAYOUT_NAME "kernel"
#else
#include <sys/stat.h>
#include <fcntl.h>
#define LAYOUT_NAME "glibc"
#endif

#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <errno.h>
#include <asm/unistd_64.h>

_Static_assert(sizeof(void *) == 8 && sizeof(long) == 8, "native LP64 ABI");
_Static_assert(sizeof(struct stat) == 144 && _Alignof(struct stat) == 8, "fallback writable extent");
_Static_assert(sizeof(struct statx) == 256 && _Alignof(struct statx) == 8, "statx writable extent");
_Static_assert(__NR_statx == 332 && __NR_newfstatat == 262, "syscall numbers");
_Static_assert(AT_FDCWD == -100, "relative pathname base");
_Static_assert(AT_STATX_SYNC_AS_STAT == 0, "follow-symlink statx flags");
_Static_assert(AT_SYMLINK_NOFOLLOW == 256, "nofollow must not be requested");
_Static_assert((STATX_BASIC_STATS | STATX_BTIME) == 4095, "Rust metadata statx mask");
_Static_assert(EINTR == 4 && EFAULT == 14 && ENOSYS == 38, "availability protocol errno");

int main(void) {
    printf("{\"schema\":\"trnm.node-path-exists.layout-witness.v1\","
           "\"layout\":\"%s\",\"stat_bytes\":%zu,\"stat_alignment\":%zu,"
           "\"statx_bytes\":%zu,\"statx_alignment\":%zu,"
           "\"statx_syscall\":%d,\"newfstatat_syscall\":%d,\"dirfd\":%d,"
           "\"statx_flags\":%d,\"newfstatat_flags\":0,\"mask\":%u}\n",
           LAYOUT_NAME, sizeof(struct stat), _Alignof(struct stat),
           sizeof(struct statx), _Alignof(struct statx),
           __NR_statx, __NR_newfstatat, AT_FDCWD, AT_STATX_SYNC_AS_STAT,
           STATX_BASIC_STATS | STATX_BTIME);
    return 0;
}
