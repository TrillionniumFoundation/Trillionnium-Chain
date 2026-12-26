#define _GNU_SOURCE 1
#include <fcntl.h>
#include <signal.h>
#include <stddef.h>
#include <stdint.h>
#include <sys/syscall.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#if !defined(__linux__) || !defined(__aarch64__)
#error explicit native Linux AArch64 ABI required
#endif
_Static_assert(sizeof(void *) == 8 && sizeof(long) == 8, "LP64 transport");
_Static_assert(sizeof(pid_t) == 4 && sizeof(int) == 4, "kernel id and signal widths");
_Static_assert(sizeof(siginfo_t) == 128, "complete siginfo storage");
_Static_assert(_Alignof(siginfo_t) == 8, "siginfo alignment");
_Static_assert(offsetof(siginfo_t, si_pid) == 16, "original Rust si_pid classification");
_Static_assert(P_PID == 1 && P_PIDFD == 3, "waitid selector identity");
_Static_assert(WEXITED == 4 && WNOHANG == 1 && WNOWAIT == 0x01000000, "waitid flags");
_Static_assert(SIGKILL == 9, "existing group signal");
_Static_assert(F_GETFL == 3 && F_SETFL == 4 && O_NONBLOCK == 2048, "borrowed pipe fcntl ABI");
_Static_assert(F_GETFD == 1 && FD_CLOEXEC == 1, "pidfd close-on-exec ABI");
_Static_assert(SYS_read == 63 && SYS_fcntl == 25, "borrowed pipe syscalls");
_Static_assert(SYS_waitid == 95 && SYS_pidfd_open == 434 && SYS_kill == 129, "process syscalls");
