#define _GNU_SOURCE 1

#if !defined(__linux__) || !defined(__x86_64__)
#error "pathname metadata witness requires Linux x86-64"
#endif

/* Read Linux UAPI S_IF* constants before libc feature selection. */
#if TRNM_PATH_METADATA_KERNEL_LAYOUT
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
_Static_assert(sizeof(struct stat) == 144 && _Alignof(struct stat) == 8, "stat extent and alignment");
_Static_assert(offsetof(struct stat, st_nlink) == 16, "stat nlink offset");
_Static_assert(sizeof(((struct stat *)0)->st_nlink) == 8, "stat nlink width");
_Static_assert(offsetof(struct stat, st_mode) == 24, "stat mode offset");
_Static_assert(sizeof(((struct stat *)0)->st_mode) == 4, "stat mode width");
_Static_assert(sizeof(struct statx) == 256 && _Alignof(struct statx) == 8, "statx extent and alignment");
_Static_assert(offsetof(struct statx, stx_nlink) == 16, "statx nlink offset");
_Static_assert(sizeof(((struct statx *)0)->stx_nlink) == 4, "statx nlink width");
_Static_assert(offsetof(struct statx, stx_mode) == 28, "statx mode offset");
_Static_assert(sizeof(((struct statx *)0)->stx_mode) == 2, "statx mode width");
_Static_assert(__NR_statx == 332 && __NR_newfstatat == 262, "syscall numbers");
_Static_assert(AT_FDCWD == -100, "relative pathname base");
_Static_assert((AT_SYMLINK_NOFOLLOW | AT_STATX_SYNC_AS_STAT) == 256, "statx no-follow flags");
_Static_assert(AT_SYMLINK_NOFOLLOW == 256, "newfstatat no-follow flag");
_Static_assert((STATX_BASIC_STATS | STATX_BTIME) == 4095, "statx mask");
_Static_assert(S_IFMT == 0170000 && S_IFREG == 0100000 && S_IFLNK == 0120000, "file type mask");
_Static_assert(EINTR == 4 && EFAULT == 14, "availability protocol errno");

int main(void) {
    printf("{\"schema\":\"trnm.node-path-metadata.statx-layout-witness.v1\","
           "\"layout\":\"%s\",\"stat\":{\"bytes\":%zu,\"alignment\":%zu,"
           "\"links_offset\":%zu,\"links_bytes\":%zu,\"mode_offset\":%zu,\"mode_bytes\":%zu},"
           "\"statx\":{\"bytes\":%zu,\"alignment\":%zu,\"links_offset\":%zu,"
           "\"links_bytes\":%zu,\"mode_offset\":%zu,\"mode_bytes\":%zu},"
           "\"statx_syscall\":%d,\"newfstatat_syscall\":%d,\"dirfd\":%d,"
           "\"flags\":%d,\"mask\":%u,\"type_mask\":%u,\"regular\":%u,\"symlink\":%u}\n",
           LAYOUT_NAME, sizeof(struct stat), _Alignof(struct stat),
           offsetof(struct stat, st_nlink), sizeof(((struct stat *)0)->st_nlink),
           offsetof(struct stat, st_mode), sizeof(((struct stat *)0)->st_mode),
           sizeof(struct statx), _Alignof(struct statx),
           offsetof(struct statx, stx_nlink), sizeof(((struct statx *)0)->stx_nlink),
           offsetof(struct statx, stx_mode), sizeof(((struct statx *)0)->stx_mode),
           __NR_statx, __NR_newfstatat, AT_FDCWD, AT_SYMLINK_NOFOLLOW | AT_STATX_SYNC_AS_STAT,
           STATX_BASIC_STATS | STATX_BTIME, (unsigned)S_IFMT, (unsigned)S_IFREG, (unsigned)S_IFLNK);
    return 0;
}
