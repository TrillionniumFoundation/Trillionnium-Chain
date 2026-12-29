#ifndef TRNM_EXECUTOR_SCHEDULE_NATIVE_V1_H
#define TRNM_EXECUTOR_SCHEDULE_NATIVE_V1_H

#include <stddef.h>
#include <stdint.h>

#if defined(__cplusplus)
extern "C" {
#endif

/* Linux x86-64 Selfhost borrowed spans. All three spans must be disjoint,
 * live for the call, and non-null even when their length is zero. Byte
 * alignment is sufficient. The caller owns all storage and retains it.
 * This is the u32 Selfhost ABI, not the packed Direct test-wrapper ABI. */
uint32_t trnm_executor_schedule_hia_v1(const uint8_t *input, size_t input_bytes,
                                     uint8_t *output, size_t output_bytes,
                                     uint8_t *scratch, size_t scratch_bytes);

enum trnm_executor_schedule_status {
    TRNM_EXECUTOR_SCHEDULE_OK = 0,
    TRNM_EXECUTOR_SCHEDULE_FRAME = 1,
    TRNM_EXECUTOR_SCHEDULE_MAGIC = 2,
    TRNM_EXECUTOR_SCHEDULE_CONFIG = 3,
    TRNM_EXECUTOR_SCHEDULE_VERSION = 5,
    TRNM_EXECUTOR_SCHEDULE_CAPACITY = 100
};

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
