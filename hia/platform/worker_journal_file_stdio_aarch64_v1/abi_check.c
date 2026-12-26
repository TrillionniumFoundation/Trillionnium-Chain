/* Bind the private syscall owner to the installed Linux AArch64 UAPI. */
#include <stddef.h>
#include <stdint.h>
#include <asm/unistd.h>
#include <asm/stat.h>
#include <linux/fcntl.h>
#include <linux/mman.h>
#if !defined(__aarch64__) || !defined(__linux__) || __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error This check requires native little-endian Linux AArch64.
#endif
_Static_assert(sizeof(void *) == 8 && sizeof(unsigned long) == 8, "AAPCS64 widths");
_Static_assert(sizeof(struct stat) == 128, "AArch64 kernel stat extent");
_Static_assert(offsetof(struct stat, st_dev) == 0, "stat dev");
_Static_assert(offsetof(struct stat, st_ino) == 8, "stat ino");
_Static_assert(offsetof(struct stat, st_mode) == 16, "stat mode");
_Static_assert(offsetof(struct stat, st_nlink) == 20, "stat nlink");
_Static_assert(offsetof(struct stat, st_uid) == 24, "stat uid");
_Static_assert(offsetof(struct stat, st_size) == 48, "stat size");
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

/* The ordinary protocol and its real errno-only notification controllers. */
#include <linux/audit.h>
#include <linux/filter.h>
#include <linux/poll.h>
#include <linux/seccomp.h>
#include <linux/time_types.h>
_Static_assert(__NR_read == 63 && __NR_write == 64 && __NR_ppoll == 73, "standard streams");
_Static_assert(__NR_dup == 23 && __NR_seccomp == 277, "startup and notification syscalls");
_Static_assert(sizeof(struct pollfd) == 8 && offsetof(struct pollfd, revents) == 6, "pollfd layout");
_Static_assert(sizeof(struct __kernel_timespec) == 16 && offsetof(struct __kernel_timespec, tv_nsec) == 8, "ppoll timeout");
_Static_assert(sizeof(struct sock_filter) == 8 && sizeof(struct sock_fprog) == 16 && offsetof(struct sock_fprog, filter) == 8, "BPF layout");
_Static_assert(sizeof(struct seccomp_notif) == 80 && sizeof(struct seccomp_notif_resp) == 24, "notification ABI");
_Static_assert(AUDIT_ARCH_AARCH64 == 0xc00000b7, "actual notification architecture");
