#define _GNU_SOURCE
#include <sys/syscall.h>
#include <sys/types.h>
#include <limits.h>
#include <fcntl.h>
_Static_assert(SYS_pidfd_open == 434, "Linux x86-64 pidfd_open number");
_Static_assert(sizeof(pid_t) == 4, "pid_t width");
_Static_assert((pid_t)-1 < 0, "pid_t signedness");
_Static_assert(sizeof(int) == 4 && INT_MAX == 2147483647, "descriptor width");
_Static_assert(sizeof(long) == 8, "raw syscall return width");
_Static_assert(F_GETFD == 1 && FD_CLOEXEC == 1, "descriptor observation constants");
