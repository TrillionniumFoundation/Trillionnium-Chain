#include <sys/socket.h>
#include <sys/syscall.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
_Static_assert(IPPROTO_TCP==6 && TCP_NODELAY==1, "TCP_NODELAY ABI");
_Static_assert(sizeof(int)==4 && sizeof(socklen_t)==4 && sizeof(void*)==8, "LP64 ABI");
#if defined(__x86_64__)
_Static_assert(SYS_setsockopt==54, "x86_64 setsockopt");
#elif defined(__aarch64__)
_Static_assert(SYS_setsockopt==208, "AArch64 setsockopt");
#else
#error unsupported target
#endif
