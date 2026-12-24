#include <sys/socket.h>
#include <sys/syscall.h>
#include <netinet/in.h>
#include <stddef.h>
_Static_assert(SYS_getpeername==205,"AArch64 getpeername");
_Static_assert(sizeof(struct sockaddr_storage)==128 && _Alignof(struct sockaddr_storage)==8,"storage layout");
_Static_assert(sizeof(socklen_t)==4 && sizeof(void*)==8,"LP64 socklen");
_Static_assert(AF_INET==2 && AF_INET6==10,"family");
_Static_assert(sizeof(struct sockaddr_in)==16 && offsetof(struct sockaddr_in,sin_port)==2 && offsetof(struct sockaddr_in,sin_addr)==4,"IPv4 layout");
_Static_assert(sizeof(struct sockaddr_in6)==28 && offsetof(struct sockaddr_in6,sin6_port)==2 && offsetof(struct sockaddr_in6,sin6_flowinfo)==4 && offsetof(struct sockaddr_in6,sin6_addr)==8 && offsetof(struct sockaddr_in6,sin6_scope_id)==24,"IPv6 layout");
