#ifndef TRNM_HIA_SNAPSHOT_DRIVER_PRIVATE_V1_H
#define TRNM_HIA_SNAPSHOT_DRIVER_PRIVATE_V1_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
#if defined(__GNUC__)
#define TRNM_SNAPSHOT_PRIVATE __attribute__((visibility("hidden")))
#else
#error "The reviewed target requires GNU-compatible hidden visibility"
#endif
typedef struct trnm_snapshot_driver trnm_snapshot_driver;

/* Private mechanical API, linked behind the component's typed public owner.
 * This header does not mint a public snapshot, row handle or authority object.
 *
 * The caller exclusively borrows a live owner for the entire call. No concurrent
 * invoke/free, mutation of the input during capture, overlapping writable output
 * slots, or free during a result borrow. Input/output pointers must be live and
 * correctly sized. Public input is at most 640 bytes (128-byte expected digests
 * plus the existing 512-byte checked path); later queries are 24 bytes and close
 * is empty. This ABI bound is checked before locking or allocating, leaves the
 * owner unchanged on failure, and adds no row/value/output limit.
 * A result belongs to the caller and survives owner destruction.
 *
 * new: null on actual provider/allocation/mapping failure.
 * invoke: 0 means the native coordinator declared an output span; its bytes still
 * carry their original HIA business result. 100 is a terminal native refusal;
 * 103 is an actual allocation/extent failure; 104 is malformed mechanical state,
 * an unsupported native dispatch, or a real lock/ABI failure. Any nonzero invoke
 * result leaves (*out,*out_len) == (null,0). Failures after entering a live
 * continuation permanently invalidate it and reset/erase private resources.
 *
 * free: best-effort destruction. It asks a live coordinator to close using its
 * documented empty input, then physically destroys the provider and buffers.
 * This void destructor cannot certify a successful business close. Call invoke
 * with empty input and observe the HIA result when close success matters.
 */
TRNM_SNAPSHOT_PRIVATE trnm_snapshot_driver *trnm_snapshot_driver_new(void);
TRNM_SNAPSHOT_PRIVATE uint64_t trnm_snapshot_driver_invoke(
    trnm_snapshot_driver *, const unsigned char *, uint64_t,
    unsigned char **, uint64_t *);
TRNM_SNAPSHOT_PRIVATE void trnm_snapshot_driver_result_free(unsigned char *);
TRNM_SNAPSHOT_PRIVATE void trnm_snapshot_driver_free(trnm_snapshot_driver *);

/* Fixed private HIA ABI. Both functions return u32, unlike the u64 provider. */
TRNM_SNAPSHOT_PRIVATE uint32_t trnm_snapshot_coordinator_step(
    const unsigned char *, uint64_t, unsigned char *, uint64_t,
    unsigned char *, uint64_t);
TRNM_SNAPSHOT_PRIVATE uint32_t trnm_snapshot_rows_step(
    const unsigned char *, uint64_t, unsigned char *, uint64_t,
    unsigned char *, uint64_t);

#ifdef __cplusplus
}
#endif
#endif

