#ifndef TRNM_WITNESS_OWNED_TRANSPORT_V25_H
#define TRNM_WITNESS_OWNED_TRANSPORT_V25_H
#include <stdint.h>
#include "../generation_witness_physical_result_v23/api.h"
#ifdef __cplusplus
extern "C" {
#endif
typedef struct trnm_pq_value trnm_pq_value;
typedef uint64_t (*trnm_witness_owned_transport_v25_local)(
    void *, uint64_t, const unsigned char *, uint64_t, unsigned char *, uint64_t);
typedef void (*trnm_witness_owned_transport_v25_release)(void *);
typedef void (*trnm_witness_owned_transport_v25_audit)(
    void *, uint64_t, const unsigned char *, uint64_t, const unsigned char *, uint64_t);
typedef struct {
    trnm_pq_value *signing;
    trnm_witness_owned_transport_v25_local clock_entropy;
    trnm_witness_transport_v23 transport;
    void *context;
    trnm_witness_owned_transport_v25_release release;
    trnm_witness_owned_transport_v25_audit audit;
    void *audit_context;
} trnm_witness_owned_transport_v25_owned;
typedef struct { uint64_t status; void *owner; } trnm_witness_owned_transport_v25_result;
typedef struct { const unsigned char *data; uint64_t bytes; } trnm_witness_owned_transport_v25_view;

/* Exact GWB15V1 operation-0 and independently supplied pins are unchanged.
 * A valid descriptor transfers its native signing value and physical context
 * on every result except199. Status199 retains both. Release runs exactly once
 * after the inner owner and PQ values are consumed. Descriptor/audit remain
 * borrowed. Ordinary live-pointer, exclusive-use, returning-callback obligations
 * apply. Frozen V17 owned PQ is the explicit dependency baseline. */
trnm_witness_owned_transport_v25_result trnm_witness_owned_transport_v25_new(
    const unsigned char *, uint64_t, const unsigned char expected_binding_id[64],
    const unsigned char expected_witness_id[32], const unsigned char expected_writer_id[32],
    const trnm_witness_owned_transport_v25_owned *);

/* Exact WRQ1 packet168; success0 publishes only authenticated checkpoint72.
 * All failures leave caller output unchanged. Only actions1/2 reach local.
 * Transport receives request3554, private reply3481 and the identical absolute
 * immutable-epoch deadline chosen by V16. COMPLETE only continues native auth.
 * Terminal codes:119 deadline,2301 EOF,2302 write-zero,2303 exact errno (in
 * last_result),107 malformed descriptor. Underlying V16 failure114 and its
 * unavailable latch are required. Context/crypto/checkpoint/final-clock/CAS
 * errors retain V16 codes. An entered failed Advance monotonically requires
 * CAS reconciliation; this never authenticates a remote observation or permits
 * automatic retry. Current is not a lease. Spans cannot overlap owner storage. */
uint64_t trnm_witness_owned_transport_v25_request(
    void *, const unsigned char *, uint64_t, unsigned char *, uint64_t);
uint64_t trnm_witness_owned_transport_v25_is_unavailable(void *);
uint64_t trnm_witness_owned_transport_v25_requires_cas_reconciliation(void *);
/* Copy112: status,unavailable,CAS reconciliation,underlying V16 status,then
 * exact V23 header80. No reply bytes. Before a completed request returns100;
 * short capacity102, busy/invalid107. All errors leave output unchanged. */
uint64_t trnm_witness_owned_transport_v25_last_result(void *, unsigned char *, uint64_t);
trnm_witness_owned_transport_v25_view trnm_witness_owned_transport_v25_binding_id(const void *);
trnm_witness_owned_transport_v25_view trnm_witness_owned_transport_v25_canonical(const void *);
/* close0/118 consumes; busy107 retains. Release cannot reenter this owner.
 * Audit10/11/20/21 retain V16 meanings;230/231 surround V23 with raw<=3577,
 * state3561;250/251 surround terminal HIA with raw224,state192. Read-only borrow.
 * A fatal impossible inner/typed contract disagreement closes admission with
 * 107 and marks unavailable, retaining the owner for one ordinary close. */
uint64_t trnm_witness_owned_transport_v25_close(void *);
#ifdef __cplusplus
}
#endif
#endif
