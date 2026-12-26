/* Host-header witness only; no pathname is modified by this executable. */
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/types.h>

_Static_assert(sizeof(void *) == 8, "native x86-64 pointer width");
_Static_assert(sizeof(long) == 8, "native x86-64 syscall return width");
_Static_assert(sizeof(mode_t) == 4, "native Linux mode_t width");
_Static_assert(SYS_chmod == 90, "x86-64 chmod syscall");
_Static_assert(S_IRWXU == 0700, "owner read/write/search permission bits");
_Static_assert(EINTR == 4, "interrupted retry errno");
_Static_assert(ENOENT == 2, "missing pathname errno");
_Static_assert(ENOTDIR == 20, "non-directory parent errno");
_Static_assert(ELOOP == 40, "symlink-loop errno");
_Static_assert(ENAMETOOLONG == 36, "overlong component errno");

int main(void) {
    printf("{\"schema\":\"trnm.node-directory-permissions.host-constants.v1\","
           "\"sys_chmod\":%d,\"mode\":%u,\"eintr\":%d,"
           "\"pointer_bytes\":%zu,\"mode_t_bytes\":%zu,"
           "\"filesystem_operations_performed\":0}\n",
           SYS_chmod, (unsigned) S_IRWXU, EINTR, sizeof(void *), sizeof(mode_t));
    return 0;
}
