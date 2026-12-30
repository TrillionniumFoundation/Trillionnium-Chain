#ifndef TRNM_ORACLE_ID_CALLABLE_V1_H
#define TRNM_ORACLE_ID_CALLABLE_V1_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Three disjoint live caller-owned spans; no pointer is retained.
 * Workspace capacity is at least 512 + 2 * input_length, without overflow.
 * Codes 0 (canonical), 1 (empty), and 2 (noncanonical) publish an LE u64
 * byte length followed by the canonical UTF-8 bytes. Code 1 has length zero.
 * Output capacity is at least 8 plus the canonical length. Other codes leave
 * the entire output unchanged. Workspace may change after input validation.
 * Output beyond the published frame and input are preserved. See CONTRACT.md.
 */
uint32_t trnm_oracle_id_hia_v1(
    const unsigned char *input, size_t input_length,
    unsigned char *output, size_t output_length,
    unsigned char *workspace, size_t workspace_length);

#ifdef __cplusplus
}
#endif
#endif
