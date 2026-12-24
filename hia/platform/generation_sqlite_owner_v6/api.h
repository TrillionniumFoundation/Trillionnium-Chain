#ifndef TRNM_GENERATION_SQLITE_OWNER_V6_H
#define TRNM_GENERATION_SQLITE_OWNER_V6_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
uint64_t trnm_generation_sqlite_owner_v6(const unsigned char *input, uint64_t input_length,
                                       unsigned char *output, uint64_t output_capacity);
#ifdef __cplusplus
}
#endif
#endif
