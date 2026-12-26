#define _GNU_SOURCE 1
#if !defined(__linux__) || !defined(__x86_64__)
#error "directory-create-all witness requires Linux GNU x86-64"
#endif
#if TRNM_DIRECTORY_CREATE_ALL_KERNEL_LAYOUT
#include <asm/stat.h>
#include <linux/stat.h>
#include <linux/fcntl.h>
#define LAYOUT "kernel"
#else
#include <sys/stat.h>
#include <fcntl.h>
#define LAYOUT "glibc"
#endif
#include <asm/unistd_64.h>
#include <errno.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

_Static_assert(sizeof(void *) == 8 && sizeof(long) == 8, "native LP64");
_Static_assert(__NR_mkdir == 83 && __NR_statx == 332 && __NR_newfstatat == 262, "syscalls");
_Static_assert(AT_FDCWD == -100 && AT_STATX_SYNC_AS_STAT == 0, "follow-symlink arguments");
_Static_assert((STATX_BASIC_STATS | STATX_BTIME) == 4095, "fixed std metadata mask");
_Static_assert(sizeof(struct statx) == 256 && _Alignof(struct statx) == 8, "statx writable span");
_Static_assert(offsetof(struct statx, stx_mode) == 28 &&
               sizeof(((struct statx *)0)->stx_mode) == 2, "statx mode");
_Static_assert(sizeof(struct stat) == 144 && _Alignof(struct stat) == 8, "newfstatat writable span");
_Static_assert(offsetof(struct stat, st_mode) == 24 &&
               sizeof(((struct stat *)0)->st_mode) == 4, "newfstatat mode");
_Static_assert(S_IFMT == 0170000 && S_IFDIR == 0040000, "directory type predicate");
_Static_assert(ENOENT == 2 && EINTR == 4 && EFAULT == 14 && EEXIST == 17 && ENOSYS == 38, "errno protocol");
_Static_assert(0777 == 511, "default mkdir mode");

int main(void) {
    printf("{\"schema\":\"trnm.node-directory-create-all.layout-witness.v1\","
           "\"layout\":\"%s\",\"mkdir\":%d,\"statx\":%d,\"newfstatat\":%d,"
           "\"dirfd\":%d,\"flags\":0,\"mask\":%u,\"mkdir_mode\":%u,"
           "\"stat_bytes\":%zu,\"stat_mode_offset\":%zu,"
           "\"statx_bytes\":%zu,\"statx_mode_offset\":%zu}\n",
           LAYOUT,__NR_mkdir,__NR_statx,__NR_newfstatat,AT_FDCWD,
           STATX_BASIC_STATS|STATX_BTIME,0777u,sizeof(struct stat),
           offsetof(struct stat,st_mode),sizeof(struct statx),offsetof(struct statx,stx_mode));
    return 0;
}
