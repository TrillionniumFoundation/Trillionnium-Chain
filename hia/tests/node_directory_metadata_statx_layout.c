#define _GNU_SOURCE 1
#if !defined(__linux__) || !defined(__x86_64__)
#error "directory metadata witness requires Linux x86-64"
#endif

#if TRNM_DIRECTORY_METADATA_KERNEL_LAYOUT
#include <asm/stat.h>
#include <linux/stat.h>
#include <linux/fcntl.h>
#define LAYOUT_NAME "kernel"
#else
#include <sys/stat.h>
#include <fcntl.h>
#define LAYOUT_NAME "glibc"
#endif

#include <sys/sysmacros.h>
#include <stddef.h>
#include <stdint.h>
#include <inttypes.h>
#include <stdio.h>
#include <errno.h>
#include <asm/unistd_64.h>

_Static_assert(sizeof(void *) == 8 && sizeof(long) == 8, "native LP64");
_Static_assert(sizeof(struct stat) == 144 && _Alignof(struct stat) == 8, "stat extent");
_Static_assert(offsetof(struct stat, st_dev) == 0, "stat dev offset");
_Static_assert(sizeof(((struct stat *)0)->st_dev) == 8, "stat dev width");
_Static_assert(offsetof(struct stat, st_ino) == 8, "stat ino offset");
_Static_assert(sizeof(((struct stat *)0)->st_ino) == 8, "stat ino width");
_Static_assert(offsetof(struct stat, st_nlink) == 16, "stat nlink offset");
_Static_assert(sizeof(((struct stat *)0)->st_nlink) == 8, "stat nlink width");
_Static_assert(offsetof(struct stat, st_mode) == 24, "stat mode offset");
_Static_assert(sizeof(((struct stat *)0)->st_mode) == 4, "stat mode width");
_Static_assert(sizeof(struct statx) == 256 && _Alignof(struct statx) == 8, "statx extent");
_Static_assert(offsetof(struct statx, stx_nlink) == 16, "statx nlink offset");
_Static_assert(sizeof(((struct statx *)0)->stx_nlink) == 4, "statx nlink width");
_Static_assert(offsetof(struct statx, stx_mode) == 28, "statx mode offset");
_Static_assert(sizeof(((struct statx *)0)->stx_mode) == 2, "statx mode width");
_Static_assert(offsetof(struct statx, stx_ino) == 32, "statx ino offset");
_Static_assert(sizeof(((struct statx *)0)->stx_ino) == 8, "statx ino width");
_Static_assert(offsetof(struct statx, stx_dev_major) == 136, "statx dev major offset");
_Static_assert(sizeof(((struct statx *)0)->stx_dev_major) == 4, "statx dev major width");
_Static_assert(offsetof(struct statx, stx_dev_minor) == 140, "statx dev minor offset");
_Static_assert(sizeof(((struct statx *)0)->stx_dev_minor) == 4, "statx dev minor width");
_Static_assert(sizeof(makedev(0, 0)) == 8, "makedev result width");
_Static_assert(__NR_statx == 332 && __NR_newfstatat == 262, "native syscall numbers");
_Static_assert(AT_FDCWD == -100 && AT_SYMLINK_NOFOLLOW == 256, "no-follow path");
_Static_assert((AT_SYMLINK_NOFOLLOW | AT_STATX_SYNC_AS_STAT) == 256, "statx flags");
_Static_assert((STATX_BASIC_STATS | STATX_BTIME) == 4095, "statx request mask");
_Static_assert(S_IFMT == 0170000 && S_IFDIR == 0040000 && S_IFLNK == 0120000, "type bits");
_Static_assert(EINTR == 4 && EFAULT == 14, "availability errno");

static uint64_t independent_device(uint32_t major_value, uint32_t minor_value) {
    return ((uint64_t)(major_value & UINT32_C(0x00000fff)) << 8)
         | ((uint64_t)(major_value & UINT32_C(0xfffff000)) << 32)
         | ((uint64_t)(minor_value & UINT32_C(0x000000ff)))
         | ((uint64_t)(minor_value & UINT32_C(0xffffff00)) << 12);
}

int main(void) {
    uint32_t values[71] = {0, 1, 255, 256, 4095, 4096, UINT32_MAX};
    size_t count = 7;
    for (unsigned bit = 0; bit < 32; ++bit) {
        values[count++] = UINT32_C(1) << bit;
        values[count++] = ~(UINT32_C(1) << bit);
    }
    size_t cases = 0;
    for (size_t a = 0; a < count; ++a) {
        for (size_t b = 0; b < count; ++b) {
            uint64_t actual = (uint64_t)makedev(values[a], values[b]);
            if (actual != independent_device(values[a], values[b])
                || major(actual) != values[a] || minor(actual) != values[b]) {
                return 2;
            }
            ++cases;
        }
    }
    if ((uint64_t)makedev(UINT32_MAX, UINT32_MAX) != UINT64_MAX) {
        return 3;
    }
    printf("{\"schema\":\"trnm.node-directory-metadata.statx-layout-witness.v1\","
           "\"layout\":\"%s\",\"stat_bytes\":%zu,\"stat_alignment\":%zu,"
           "\"stat_dev_offset\":%zu,\"stat_dev_bytes\":%zu,"
           "\"stat_ino_offset\":%zu,\"stat_ino_bytes\":%zu,"
           "\"stat_nlink_offset\":%zu,\"stat_nlink_bytes\":%zu,"
           "\"stat_mode_offset\":%zu,\"stat_mode_bytes\":%zu,"
           "\"statx_bytes\":%zu,\"statx_alignment\":%zu,"
           "\"statx_nlink_offset\":%zu,\"statx_nlink_bytes\":%zu,"
           "\"statx_mode_offset\":%zu,\"statx_mode_bytes\":%zu,"
           "\"statx_ino_offset\":%zu,\"statx_ino_bytes\":%zu,"
           "\"statx_dev_major_offset\":%zu,\"statx_dev_major_bytes\":%zu,"
           "\"statx_dev_minor_offset\":%zu,\"statx_dev_minor_bytes\":%zu,"
           "\"statx_syscall\":%d,\"newfstatat_syscall\":%d,"
           "\"dirfd\":%d,\"flags\":%d,\"mask\":%u,"
           "\"type_mask\":%u,\"directory\":%u,\"symlink\":%u,"
           "\"device_encoding_cases\":%zu,\"maximum_device\":%" PRIu64 "}\n",
           LAYOUT_NAME, sizeof(struct stat), _Alignof(struct stat),
           offsetof(struct stat, st_dev), sizeof(((struct stat *)0)->st_dev),
           offsetof(struct stat, st_ino), sizeof(((struct stat *)0)->st_ino),
           offsetof(struct stat, st_nlink), sizeof(((struct stat *)0)->st_nlink),
           offsetof(struct stat, st_mode), sizeof(((struct stat *)0)->st_mode),
           sizeof(struct statx), _Alignof(struct statx),
           offsetof(struct statx, stx_nlink), sizeof(((struct statx *)0)->stx_nlink),
           offsetof(struct statx, stx_mode), sizeof(((struct statx *)0)->stx_mode),
           offsetof(struct statx, stx_ino), sizeof(((struct statx *)0)->stx_ino),
           offsetof(struct statx, stx_dev_major), sizeof(((struct statx *)0)->stx_dev_major),
           offsetof(struct statx, stx_dev_minor), sizeof(((struct statx *)0)->stx_dev_minor),
           __NR_statx, __NR_newfstatat, AT_FDCWD,
           AT_SYMLINK_NOFOLLOW | AT_STATX_SYNC_AS_STAT,
           STATX_BASIC_STATS | STATX_BTIME, (unsigned)S_IFMT, (unsigned)S_IFDIR,
           (unsigned)S_IFLNK, cases, (uint64_t)makedev(UINT32_MAX, UINT32_MAX));
    return 0;
}
