#define _GNU_SOURCE
#include <sys/syscall.h>
#include <sys/types.h>
#include <signal.h>
#include <limits.h>
_Static_assert(SYS_kill == 62, "Linux x86-64 kill number");
_Static_assert(SIGKILL == 9, "existing Worker cleanup signal");
_Static_assert(sizeof(pid_t) == 4 && (pid_t)-1 < 0, "signed pid_t width");
_Static_assert(sizeof(int) == 4 && INT_MAX == 2147483647, "signal argument width");
_Static_assert(sizeof(long) == 8, "raw syscall return width");
