#ifndef TRNM_EXECUTOR_SCHEDULE_AARCH64_V1_H
#define TRNM_EXECUTOR_SCHEDULE_AARCH64_V1_H

#include <stddef.h>
#include <stdint.h>

#if defined(__cplusplus)
extern "C" {
#endif

/* Linux LP64 AArch64, synchronous AAPCS64, six pointer/length arguments.
 * Each nonempty span must be live, non-null, and disjoint from the other
 * nonempty spans. Each length must fit isize::MAX. Empty spans do not access
 * their pointer. Byte alignment is sufficient. The caller owns all storage.
 * The explicit entry returns the original u32 Core status or an ABI guard
 * status below. It checks lengths, address wrap, and overlap before Core.
 * Guard rejection does not read or write caller memory. Allocation liveness
 * and exclusive ownership remain caller obligations. */
uint32_t trnm_executor_schedule_aarch64_hia_v1(const uint8_t *input, size_t input_bytes,
                                     uint8_t *output, size_t output_bytes,
                                     uint8_t *scratch, size_t scratch_bytes);

enum trnm_executor_schedule_aarch64_status {
    TRNM_EXECUTOR_SCHEDULE_AARCH64_OK = 0,
    TRNM_EXECUTOR_SCHEDULE_AARCH64_FRAME = 1,
    TRNM_EXECUTOR_SCHEDULE_AARCH64_MAGIC = 2,
    TRNM_EXECUTOR_SCHEDULE_AARCH64_CONFIG = 3,
    TRNM_EXECUTOR_SCHEDULE_AARCH64_VERSION = 5,
    TRNM_EXECUTOR_SCHEDULE_AARCH64_CAPACITY = 100
};

#define TRNM_EXECUTOR_SCHEDULE_AARCH64_ABI_EXTENT UINT32_C(0x80000001)
#define TRNM_EXECUTOR_SCHEDULE_AARCH64_ABI_NULL UINT32_C(0x80000002)
#define TRNM_EXECUTOR_SCHEDULE_AARCH64_ABI_ADDRESS UINT32_C(0x80000003)
#define TRNM_EXECUTOR_SCHEDULE_AARCH64_ABI_ALIAS UINT32_C(0x80000004)

/* EXSCH001 has a 128-byte header followed by transaction descriptors,
 * object/version pairs, and opaque payload bytes; all words are LE u64.
 * Operations: 0 grouping, 1 pair conflict, 2 adaptive decision.
 * Strategies: 0 Original, 1 FootprintDesc, 2 WriteFirst, 3 WriteLast,
 * 4 HotBucketInterleave, 5 AutoAdaptive, 6 AggressiveGreedy.
 * Required scratch: 4096 + 168*transaction_count + 72*reference_count.
 * Output capacity: 264 + 16*transaction_count for op 0; 256 otherwise.
 * All arithmetic must be checked before allocation.
 * Input is immutable. Every rejection leaves output unchanged. Scratch
 * is unchanged for 1/2/3/100; version rejection 5 may use its validated
 * prefix. No call writes beyond its provided spans or required scratch.
 * Success leaves output bytes beyond its declared result unchanged. */

#if defined(__cplusplus)
}
#endif
#endif
