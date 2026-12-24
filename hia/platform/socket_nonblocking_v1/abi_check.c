#include <sys/ioctl.h>
#include <sys/syscall.h>
#include <fcntl.h>
_Static_assert(FIONBIO==0x5421, "FIONBIO");
_Static_assert(SYS_ioctl==16,"ioctl number");
_Static_assert(O_NONBLOCK==0x800,"nonblock");
