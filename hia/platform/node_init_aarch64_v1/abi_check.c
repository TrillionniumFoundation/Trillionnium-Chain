#define _GNU_SOURCE
#include <asm/unistd.h>
#include <fcntl.h>
#include <limits.h>
#include <stddef.h>
#include <stdint.h>
#include <sys/types.h>
#include "../node_init_io_v1/node_init_io.h"
#include "../node_init_cleanup_v1/node_init_cleanup.h"
#if !defined(__linux__) || !defined(__aarch64__) || __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error "Node initialization profile requires native little-endian Linux AArch64"
#endif
_Static_assert(sizeof(void *) == 8 && sizeof(size_t) == 8 && sizeof(ssize_t) == 8, "LP64 spans");
_Static_assert(sizeof(int) == 4 && CHAR_BIT == 8, "descriptor and byte ABI");
_Static_assert(__NR_read == 63 && __NR_write == 64 && __NR_fsync == 82, "I/O syscall ABI");
_Static_assert(__NR_unlinkat == 35 && __NR_openat == 56 && __NR_close == 57, "cleanup syscall ABI");
_Static_assert(AT_FDCWD == -100 && O_RDONLY == 0 && O_CLOEXEC == 524288, "open and unlink flags");
_Static_assert(TRNM_NODE_INIT_WRITE_ZERO_V1 == UINT64_C(0x100000000), "WriteZero envelope");
_Static_assert(TRNM_NODE_INIT_CONTRACT_FAILURE_V1 == UINT64_C(0x100000001), "contract envelope");
