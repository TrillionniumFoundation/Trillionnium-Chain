#ifndef TRNM_WITNESS_CONSTRUCTOR_V17_H
#define TRNM_WITNESS_CONSTRUCTOR_V17_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

typedef struct trnm_pq_value trnm_pq_value;
typedef uint64_t (*trnm_witness_constructor_v17_physical)(
    void *, uint64_t, const unsigned char *, uint64_t, unsigned char *, uint64_t);
typedef void (*trnm_witness_constructor_v17_release)(void *);
typedef void (*trnm_witness_constructor_v17_audit)(
    void *, uint64_t, const unsigned char *, uint64_t, const unsigned char *, uint64_t);
typedef struct {
    trnm_pq_value *signing;
    trnm_witness_constructor_v17_physical physical;
    void *context;
    trnm_witness_constructor_v17_release release;
    trnm_witness_constructor_v17_audit audit;
    void *audit_context;
} trnm_witness_constructor_v17_owned;
typedef struct { uint64_t status; void *owner; } trnm_witness_constructor_v17_result;
typedef struct { const unsigned char *data; uint64_t bytes; } trnm_witness_constructor_v17_view;

/* The request is the exact GWB15V1 operation-0 wrapper. The three pins must
 * come from the caller's independent authority owner, never from this call's
 * untrusted request. The binding pin covers generation, context and role keys.
 * A non-null descriptor requires non-null physical/release functions. Status
 * 199 rejects that descriptor WITHOUT taking ownership. Every other result
 * consumes its live PQ value and physical context, including business errors
 * and allocation failure. A wrong-kind live PQ value is dropped and rejected.
 * The descriptor itself remains caller storage. Audit context is borrowed.
 * Ordinary C live-pointer, exclusive-use and returning-callback obligations
 * apply; this is not an arbitrary foreign-pointer validation interface. */
trnm_witness_constructor_v17_result trnm_witness_constructor_v17_new(
    const unsigned char *request, uint64_t request_bytes,
    const unsigned char expected_binding_id[64],
    const unsigned char expected_witness_id[32],
    const unsigned char expected_writer_id[32],
    const trnm_witness_constructor_v17_owned *owned);

/* Same exact WRQ1 packet168 and checkpoint72 contract as the private v16 owner.
 * Only actions 1 clock, 2 entropy and 4 transport reach physical. Action 3
 * sign+selfverify and 5 witness verification execute actual native PQ owners.
 * The physical epoch never changes and transport keeps the supplied deadline.
 * Input/output may not overlap outer or inner owner storage. */
uint64_t trnm_witness_constructor_v17_request(
    void *, const unsigned char *, uint64_t, unsigned char *, uint64_t);
uint64_t trnm_witness_constructor_v17_is_unavailable(void *);
/* Read-only borrowed public bytes; expire at close, cannot be modified. */
trnm_witness_constructor_v17_view trnm_witness_constructor_v17_binding_id(const void *);
trnm_witness_constructor_v17_view trnm_witness_constructor_v17_canonical(const void *);
/* Close private v16 first, then the three PQ owners and physical context.
 * A busy/invalid return107 retains the live owner. Successful close0 consumes
 * it. Internal cleanup status118 also consumes it and must not be retried. */
uint64_t trnm_witness_constructor_v17_close(void *);

#ifdef __cplusplus
}
#endif
#endif
