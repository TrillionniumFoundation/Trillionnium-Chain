#define _DEFAULT_SOURCE 1
/* Bind the private syscall owner to the installed Linux AArch64 UAPI. */
#include <stddef.h>
#include <stdint.h>
#include <asm/unistd.h>
#define stat trnm_kernel_stat
#include <asm/stat.h>
#undef stat
#include <linux/fcntl.h>
#include <linux/mman.h>
#if !defined(__aarch64__) || !defined(__linux__) || __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error This check requires native little-endian Linux AArch64.
#endif
_Static_assert(sizeof(void *) == 8 && sizeof(unsigned long) == 8, "AAPCS64 widths");
_Static_assert(sizeof(struct trnm_kernel_stat) == 128, "AArch64 kernel stat extent");
_Static_assert(offsetof(struct trnm_kernel_stat, st_dev) == 0, "stat dev");
_Static_assert(offsetof(struct trnm_kernel_stat, st_ino) == 8, "stat ino");
_Static_assert(offsetof(struct trnm_kernel_stat, st_mode) == 16, "stat mode");
_Static_assert(offsetof(struct trnm_kernel_stat, st_nlink) == 20, "stat nlink");
_Static_assert(offsetof(struct trnm_kernel_stat, st_uid) == 24, "stat uid");
_Static_assert(offsetof(struct trnm_kernel_stat, st_size) == 48, "stat size");
_Static_assert(__NR_openat == 56 && __NR_close == 57, "open/close syscalls");
_Static_assert(__NR_flock == 32 && __NR_fcntl == 25, "lock syscalls");
_Static_assert(__NR_fstat == 80 && __NR_newfstatat == 79 && __NR_statx == 291, "metadata syscalls");
_Static_assert(__NR_mmap == 222 && __NR_munmap == 215, "mapping syscalls");
_Static_assert(__NR_clock_gettime == 113 && __NR_nanosleep == 101, "deadline syscalls");
_Static_assert(__NR_geteuid == 175, "owner uid");
_Static_assert(__NR_rt_sigaction == 134 && __NR_rt_sigprocmask == 135, "signal syscalls");
_Static_assert(__NR_getpid == 172 && __NR_gettid == 178 && __NR_tgkill == 131 && __NR_exit_group == 94, "fatal syscalls");
_Static_assert((O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK) == 0x88800, "file flags");
_Static_assert(O_RDWR == 2 && O_CREAT == 0x40, "file options");
_Static_assert(AT_FDCWD == -100 && AT_SYMLINK_NOFOLLOW == 0x100 && AT_EMPTY_PATH == 0x1000, "metadata flags");
_Static_assert((PROT_READ | PROT_WRITE) == 3 && (MAP_PRIVATE | MAP_ANONYMOUS) == 0x22, "mapping flags");
_Static_assert(LOCK_SH == 1 && LOCK_EX == 2 && LOCK_NB == 4 && LOCK_UN == 8 && F_GETFD == 1, "descriptor flags");
typedef uint64_t (*file_open_abi)(const uint8_t *, uint64_t, uint64_t, uint64_t, void **);
_Static_assert(sizeof(file_open_abi) == 8, "native file owner function address");

#include <sys/stat.h>
#include <linux/stat.h>
#include <errno.h>
_Static_assert(__NR_mkdirat == 34, "directory syscall");
_Static_assert(sizeof(struct statx) == 256 && offsetof(struct statx, stx_mode) == 28, "following statx mode");
_Static_assert(S_IFMT == 0xf000 && S_IFDIR == 0x4000, "directory type bits");
_Static_assert(ENOENT == 2 && EEXIST == 17 && EFAULT == 14, "directory/cache errno domain");
