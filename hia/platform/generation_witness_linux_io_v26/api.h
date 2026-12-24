#ifndef TRNM_WITNESS_LINUX_IO_V26_H
#define TRNM_WITNESS_LINUX_IO_V26_H
#include <stdint.h>
#include "../generation_witness_physical_result_v23/api.h"
#ifdef __cplusplus
extern "C" {
#endif
typedef struct { uint64_t status; void *context; } trnm_witness_linux_io_v26_result;
/* The caller retains fd on every result. Success owns a distinct CLOEXEC
 * duplicate of a live Unix stream socket. No shared status flags are changed.
 * A constructor failure reports errno and a null context. */
trnm_witness_linux_io_v26_result trnm_witness_linux_io_v26_new(int64_t fd);
/* Action1: elapsed monotonic ns8 from the immutable constructor epoch.
 * Action2: fresh kernel entropy32. Failures return UINT64_MAX and preserve
 * output. All pointers are live exclusive borrows for the complete call. */
uint64_t trnm_witness_linux_io_v26_local(void *, uint64_t, const unsigned char *,
    uint64_t, unsigned char *, uint64_t);
/* Exact request3554/reply3481 descriptor from V23. The input deadline uses
 * this context's clock epoch and is never restarted. COMPLETE is unauthenticated.
 * Terminal errno, partial progress and the actual completion clock are retained. */
void trnm_witness_linux_io_v26_transport(void *, const unsigned char *, uint64_t,
    uint64_t, unsigned char *, uint64_t, trnm_witness_physical_result_v23 *);
/* Exclusive close0/118 consumes; busy107 retains. Do not reuse a consumed
 * pointer. Release is the callback form, requiring a live idle context. */
uint64_t trnm_witness_linux_io_v26_close(void *);
void trnm_witness_linux_io_v26_release(void *);
#ifdef __cplusplus
}
#endif
#endif
