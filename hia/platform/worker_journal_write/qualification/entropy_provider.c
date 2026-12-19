/* Qualification-only platform ABI provider. Every invocation enters the real
 * kernel getrandom syscall. This bypasses libc's private vDSO cache so the
 * external kernel controller can exercise cold/warm errno branches. No bytes,
 * successful counts, errno values or journal outcomes are manufactured here. */
#define _GNU_SOURCE
#include <stddef.h>
#include <sys/types.h>
#include <sys/syscall.h>
#include <unistd.h>
ssize_t getrandom(void *destination, size_t length, unsigned int flags) {
    return syscall(SYS_getrandom, destination, length, flags);
}
