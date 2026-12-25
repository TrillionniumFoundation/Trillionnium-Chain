/* The original six borrowed byte arguments and u32 status on AAPCS64. */
#include <stddef.h>
#include <stdint.h>
#if !defined(__aarch64__) || !defined(__linux__)
#error Native Linux AArch64 is required.
#endif
#if __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error Little-endian AArch64 is required.
#endif
_Static_assert(sizeof(void *) == 8, "64-bit pointers");
_Static_assert(sizeof(size_t) == 8, "64-bit byte extents");
_Static_assert(sizeof(uint32_t) == 4, "original u32 status");
_Static_assert(sizeof(uint64_t) == 8, "original u64 values");
typedef uint32_t (*worker_decision_abi)(const uint8_t *, size_t, uint8_t *,
                                      size_t, uint8_t *, size_t);
_Static_assert(sizeof(worker_decision_abi) == 8, "AAPCS64 function address");
/* Execution is qualified through the unchanged original Rust C-ABI callers. */
