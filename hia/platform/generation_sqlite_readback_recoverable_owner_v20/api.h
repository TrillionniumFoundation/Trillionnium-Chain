#ifndef TRNM_GENERATION_RECOVERABLE_OWNER_V20_H
#define TRNM_GENERATION_RECOVERABLE_OWNER_V20_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef struct trnm_pq_value trnm_pq_value;
typedef uint64_t (*trnm_generation_recoverable_owner_v20_physical)(
    void *, uint64_t, const unsigned char *, uint64_t, unsigned char *, uint64_t);
typedef void (*trnm_generation_recoverable_owner_v20_release)(void *);
typedef void (*trnm_generation_recoverable_owner_v20_audit)(
    void *, uint64_t, const unsigned char *, uint64_t, const unsigned char *, uint64_t);
typedef struct {
    trnm_pq_value *signing;
    trnm_generation_recoverable_owner_v20_physical physical;
    void *context;
    trnm_generation_recoverable_owner_v20_release release;
    trnm_generation_recoverable_owner_v20_audit audit;
    void *audit_context;
} trnm_generation_recoverable_owner_v20_owned;
typedef struct { uint64_t status; void *owner; } trnm_generation_recoverable_owner_v20_result;

enum trnm_generation_recoverable_owner_v20_status {
    TRNM_GENERATION_V20_OK = 0,
    TRNM_GENERATION_V20_BUSY = 107,
    TRNM_GENERATION_V20_CONSUMED_WITH_CLEANUP_ERROR = 118,
    TRNM_GENERATION_V20_CLEANUP_ONLY = 119,
    TRNM_GENERATION_V20_DESCRIPTOR_RETAINED = 199
};

/* The exact GC18 frame, authority pins and native signing-key contract are
 * unchanged. Constructor checks keep the V18 order: descriptor, outer ranges,
 * frame, Witness construction, readback construction. No database is created.
 *
 * Ownership is determined by BOTH fields of the result:
 *   status0:   non-NULL operational owner owns signer and physical context.
 *   status119: non-NULL cleanup-only owner owns signer and physical context.
 *              Keep its audit storage alive, inspect construction_error(), and
 *              close it. No read/request/getter can activate this handle.
 *   status199: NULL owner; caller retains signer and physical context.
 *   otherwise: NULL owner; signer and physical context have been consumed.
 *
 * A status119 is returned only when a failed constructor cannot yet close a
 * nested live owner. It does not claim that reclamation has already completed.
 * The descriptor itself is borrowed only for new(); its audit context remains
 * borrowed until a consuming close. The physical context must be a separate
 * allocation from the caller's wrapper and audit context. Live pointers,
 * exclusive use and callbacks that return normally are required.
 */
trnm_generation_recoverable_owner_v20_result trnm_generation_recoverable_owner_v20_new(
    const unsigned char *, uint64_t,
    const unsigned char expected_binding_id[64],
    const unsigned char expected_witness_id[32],
    const unsigned char expected_writer_id[32],
    const trnm_generation_recoverable_owner_v20_owned *);

/* A cleanup-only owner returns119 before reading or changing caller buffers.
 * Reentry while an operation/close owns the borrow returns107 instead.
 * Otherwise these retain the complete V18/V11 readback and V17/V16 WRQ1 ABIs.
 */
uint64_t trnm_generation_recoverable_owner_v20_read(
    void *, const unsigned char *, unsigned char *, uint64_t);
uint64_t trnm_generation_recoverable_owner_v20_request(
    void *, const unsigned char *, uint64_t, unsigned char *, uint64_t);
uint64_t trnm_generation_recoverable_owner_v20_is_quarantined(void *);
uint64_t trnm_generation_recoverable_owner_v20_is_witness_unavailable(void *);
/* Returns the original constructor rejection (normally117) on a cleanup-only
 * handle, zero on an operational handle,107 while busy and100 for NULL.
 * It never transfers ownership or resets a pending cleanup.
 */
uint64_t trnm_generation_recoverable_owner_v20_construction_error(void *);
/* Close107 retains the same handle and callback storage for a later close.
 * Close0 and close118 consume it; the pointer must never be retried after either.
 * Readback closes before Witness/PQ and the physical context. All public calls
 * reentered during destruction return107 and leave their output buffers intact.
 */
uint64_t trnm_generation_recoverable_owner_v20_close(void *);
#ifdef __cplusplus
}
#endif
#endif
