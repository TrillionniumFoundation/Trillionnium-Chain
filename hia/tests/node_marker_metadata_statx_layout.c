#define _GNU_SOURCE 1
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <asm/unistd_64.h>
#if TRNM_MARKER_METADATA_KERNEL_STATX
#include <linux/stat.h>
#include <linux/fcntl.h>
#define LAYOUT_NAME "kernel"
#else
#include <sys/stat.h>
#include <fcntl.h>
#define LAYOUT_NAME "glibc"
#endif

_Static_assert(sizeof(void *) == 8, "x86-64 pointer ABI");
_Static_assert(sizeof(long) == 8, "LP64 long ABI");
_Static_assert(sizeof(struct statx) == 256, "statx output extent");
_Static_assert(_Alignof(struct statx) == 8, "statx output alignment");
_Static_assert(offsetof(struct statx, stx_nlink) == 16, "statx nlink offset");
_Static_assert(sizeof(((struct statx *)0)->stx_nlink) == 4, "statx nlink width");
_Static_assert(offsetof(struct statx, stx_mode) == 28, "statx mode offset");
_Static_assert(sizeof(((struct statx *)0)->stx_mode) == 2, "statx mode width");
_Static_assert(__NR_statx == 332, "statx syscall number");
_Static_assert(__NR_fstat == 5, "fstat syscall number");
_Static_assert((AT_EMPTY_PATH | AT_STATX_SYNC_AS_STAT) == 4096, "statx flags");
_Static_assert((STATX_BASIC_STATS | STATX_BTIME) == 4095, "statx mask");

int main(void) {
    printf("{\"schema\":\"trnm.node-marker-metadata.statx-layout-witness.v1\","
           "\"layout\":\"%s\",\"sizeof_statx\":%zu,\"alignof_statx\":%zu,"
           "\"nlink\":{\"offset\":%zu,\"bytes\":%zu},"
           "\"mode\":{\"offset\":%zu,\"bytes\":%zu},"
           "\"statx_syscall\":%d,\"fstat_syscall\":%d,"
           "\"flags\":%d,\"mask\":%u}\n",
           LAYOUT_NAME, sizeof(struct statx), _Alignof(struct statx),
           offsetof(struct statx, stx_nlink), sizeof(((struct statx *)0)->stx_nlink),
           offsetof(struct statx, stx_mode), sizeof(((struct statx *)0)->stx_mode),
           __NR_statx, __NR_fstat, AT_EMPTY_PATH | AT_STATX_SYNC_AS_STAT,
           STATX_BASIC_STATS | STATX_BTIME);
    return 0;
}
