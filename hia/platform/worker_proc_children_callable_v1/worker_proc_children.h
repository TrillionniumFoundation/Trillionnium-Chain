#ifndef TRNM_WORKER_PROC_CHILDREN_CALLABLE_V1_H
#define TRNM_WORKER_PROC_CHILDREN_CALLABLE_V1_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Three disjoint live caller-owned spans; no pointer is retained. Input is
 * read-only. Success writes u64 count + ascending unique u32 IDs in LE order.
 * All failures preserve both entire mutable spans. See CONTRACT.md for bounds. */
uint32_t trnm_worker_proc_children_hia_v1(
    const unsigned char *input, size_t input_length,
    unsigned char *output, size_t output_length,
    unsigned char *scratch, size_t scratch_length);

#ifdef __cplusplus
}
#endif
#endif
