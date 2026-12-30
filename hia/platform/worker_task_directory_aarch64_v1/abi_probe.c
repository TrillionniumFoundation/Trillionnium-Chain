/* Actual Linux AArch64 kernel UAPI, independently checked from canonical NDN1. */
#include <stddef.h>
#include <stdio.h>
#include <asm/stat.h>
#include <asm/unistd.h>
#include <linux/fcntl.h>
_Static_assert(sizeof(struct stat) == 128, "actual AArch64 stat extent");
_Static_assert(offsetof(struct stat, st_mode) == 16, "actual AArch64 stat mode offset");
_Static_assert(sizeof(((struct stat *)0)->st_mode) == 4, "actual mode width");
_Static_assert(offsetof(struct stat, st_blksize) == 56, "actual block-size offset");
_Static_assert(sizeof(((struct stat *)0)->st_blksize) == 4, "actual signed block-size width");
_Static_assert(__NR_openat == 56 && __NR_fstat == 80 && __NR_getdents64 == 61 && __NR_close == 57,
               "actual AArch64 syscall numbers");
_Static_assert((O_DIRECTORY | O_CLOEXEC | O_NONBLOCK) == 542720 && AT_FDCWD == -100,
               "actual directory flags");
int main(void) {
    puts("{\"status\":\"PASS\",\"stat_bytes\":128,\"mode_offset\":16,\"mode_width\":4,"
         "\"blksize_offset\":56,\"blksize_width\":4,\"syscalls\":[56,80,61,57],"
         "\"directory_flags\":542720,\"at_fdcwd\":-100}");
    return 0;
}
