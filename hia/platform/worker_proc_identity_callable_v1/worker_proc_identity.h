#ifndef TRNM_WORKER_PROC_IDENTITY_CALLABLE_V1_H
#define TRNM_WORKER_PROC_IDENTITY_CALLABLE_V1_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Spans are disjoint, live and caller-owned. Input is read-only; no pointer is
 * retained. Success writes twenty output bytes. Every failure is atomic. */
uint32_t trnm_worker_proc_identity_hia_v1(
    const unsigned char *input, size_t input_length,
    unsigned char *output, size_t output_length,
    unsigned char *scratch, size_t scratch_length);

#ifdef __cplusplus
}
#endif
#endif
