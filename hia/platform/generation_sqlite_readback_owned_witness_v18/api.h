#ifndef TRNM_GENERATION_OWNED_WITNESS_V18_H
#define TRNM_GENERATION_OWNED_WITNESS_V18_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef struct trnm_pq_value trnm_pq_value;
typedef uint64_t (*trnm_generation_owned_witness_v18_physical)(
    void *, uint64_t, const unsigned char *, uint64_t, unsigned char *, uint64_t);
typedef void (*trnm_generation_owned_witness_v18_release)(void *);
typedef void (*trnm_generation_owned_witness_v18_audit)(
    void *, uint64_t, const unsigned char *, uint64_t, const unsigned char *, uint64_t);
typedef struct {
    trnm_pq_value *signing;
    trnm_generation_owned_witness_v18_physical physical;
    void *context;
    trnm_generation_owned_witness_v18_release release;
    trnm_generation_owned_witness_v18_audit audit;
    void *audit_context;
} trnm_generation_owned_witness_v18_owned;
typedef struct { uint64_t status; void *owner; } trnm_generation_owned_witness_v18_result;

/* GC18 + LE32 GCN1 bytes + LE32 GWB15V1 bytes + reserved zero32,
 * followed by exact GCN1 and generation-binding operation-0 packets.
 * Both independently authenticated contexts must be identical. The three
 * authority pins come from a separate authority owner, never the input packet.
 * Signer must be a live owned signing value from this same image's PQ exports.
 * Descriptor status199 retains signer/context; every other constructor result
 * consumes them. Descriptor storage is borrowed only during new(). Audit storage
 * stays borrowed through close. The physical context allocation must be separate
 * from the caller's outer wrapper/audit storage.
 * Ordinary C live-pointer, exclusive-use, returning-callback rules apply.
 * An unexpected nested close refusal on construction retains its callback
 * storage; complete exceptional-error reclamation is not qualified. */
trnm_generation_owned_witness_v18_result trnm_generation_owned_witness_v18_new(
    const unsigned char *, uint64_t,
    const unsigned char expected_binding_id[64],
    const unsigned char expected_witness_id[32],
    const unsigned char expected_writer_id[32],
    const trnm_generation_owned_witness_v18_owned *);

/* Same complete GRB8 readback as V11, with actual native Current from this
 * owner's V17/V16/PQ composition. ID is32 bytes; output cap>=720, up to6221.
 * Unknown108 preserves original double-history authentication and quarantine.
 * The authenticated Current result is not a lease. No original mutation or
 * database initialization path is retired by this interface. */
uint64_t trnm_generation_owned_witness_v18_read(
    void *, const unsigned char *, unsigned char *, uint64_t);
/* Exact WRQ1 request168 and checkpoint72 ABI, including original operation
 * ordering, private state, optional inherited deadline and250ms ceiling.
 * Public qualification states precisely which normal cases actually ran. */
uint64_t trnm_generation_owned_witness_v18_request(
    void *, const unsigned char *, uint64_t, unsigned char *, uint64_t);
uint64_t trnm_generation_owned_witness_v18_is_quarantined(void *);
uint64_t trnm_generation_owned_witness_v18_is_witness_unavailable(void *);
/* Busy107 retains. Close0 and internal cleanup118 consume; never retry118.
 * Readback closes first, then Witness/PQ/physical context. Audit borrows must
 * outlive that entire sequence. Reentrant calls during close return107. */
uint64_t trnm_generation_owned_witness_v18_close(void *);
#ifdef __cplusplus
}
#endif
#endif
