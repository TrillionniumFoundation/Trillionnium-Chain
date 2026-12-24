#ifndef TRNM_GENERATION_SQLITE_OWNER_V7_H
#define TRNM_GENERATION_SQLITE_OWNER_V7_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Linux x86-64 SysV only. Unchanged GPO3 input, <=17040 bytes.
 * Success publishes exactly 40 bytes: little-endian sequence then 32-byte root.
 * Every nonzero result leaves the complete external output unchanged. */
uint64_t trnm_generation_sqlite_owner_v7(
    const unsigned char *input, uint64_t input_length,
    unsigned char *output, uint64_t output_capacity);
#ifdef __cplusplus
}
#endif
#endif
