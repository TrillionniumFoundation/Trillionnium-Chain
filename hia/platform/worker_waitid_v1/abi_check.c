#define _GNU_SOURCE 1
#include <stddef.h>
#include <signal.h>
#include <sys/syscall.h>
#include <sys/wait.h>
_Static_assert(sizeof(siginfo_t) == 128, "Linux x86-64 siginfo size");
_Static_assert(_Alignof(siginfo_t) == 8, "Linux x86-64 siginfo alignment");
_Static_assert(offsetof(siginfo_t, si_pid) == 16, "Linux x86-64 sigchld pid");
_Static_assert(SYS_waitid == 247, "Linux x86-64 waitid");
_Static_assert(P_PID == 1 && P_PIDFD == 3, "original id types");
_Static_assert(WEXITED == 4 && WNOHANG == 1 && WNOWAIT == 0x01000000, "original wait flags");
int trnm_worker_waitid_abi_check(void) { return 0; }
