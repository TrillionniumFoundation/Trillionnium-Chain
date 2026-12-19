#ifndef TRNM_GENERATION_NATIVE_MUTATION_V29_H
#define TRNM_GENERATION_NATIVE_MUTATION_V29_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef struct trnm_pq_value trnm_pq_value;
typedef void (*trnm_generation_native_mutation_v29_audit)(
    void *, uint64_t, const unsigned char *, uint64_t, const unsigned char *, uint64_t);
typedef uint64_t (*trnm_generation_native_mutation_v29_node)(
    void *, uint64_t, const unsigned char *, uint64_t, unsigned char *, uint64_t);
typedef struct {
    trnm_pq_value *signing;
    int32_t fd;
    uint32_t reserved;
    trnm_generation_native_mutation_v29_audit audit;
    void *audit_context;
} trnm_generation_native_mutation_v29_owned;
typedef struct { uint64_t status; void *owner; } trnm_generation_native_mutation_v29_result;

/* Linux x86-64. Exact GC18 frame and independent binding/witness/writer pins.
 * signing is a live same-image native PQ value. reserved must be zero.
 * The caller always retains fd. A successful native physical constructor
 * creates a distinct CLOEXEC duplicate without changing shared file flags.
 * Clock, entropy, transport and release are fixed native functions; this
 * descriptor admits no host physical or cryptographic callback.
 *
 * 0: operational owner; 119: reachable cleanup-only owner. Both hold signing
 * and the native duplicate until consuming close. 199: no adoption; the caller
 * retains signing. (0x100000000 | errno): native provider creation refused
 * before adoption; the low32 preserve actual errno, signing remains with the
 * caller, and owner is NULL. Every other failure consumes signing and releases
 * the duplicate. An inner199 releases only the factory's temporary duplicate.
 * Audit storage remains a synchronous read-only borrow through consuming close,
 * including cleanup-only ownership. All pointers are valid exclusive borrows.
 */
trnm_generation_native_mutation_v29_result trnm_generation_native_mutation_v29_new(
    const unsigned char *, uint64_t,
    const unsigned char expected_binding_id[64],
    const unsigned char expected_witness_id[32],
    const unsigned char expected_writer_id[32],
    const trnm_generation_native_mutation_v29_owned *);

/* Exact constructor-bound GP12. Success publishes ID32 + LE event-count8 +
 * event-root32 after actual HIA prepare, complete physical checkpoint reads and
 * authenticated Current/Advance. Every failure preserves the caller output.
 * The real Node clock/funding/claim capability is borrowed for this call only.
 */
uint64_t trnm_generation_native_mutation_v29_prepare(
    void *, const unsigned char *, uint64_t, unsigned char *, uint64_t,
    void *node_context, trnm_generation_native_mutation_v29_node node_call);
uint64_t trnm_generation_native_mutation_v29_is_quarantined(void *);
uint64_t trnm_generation_native_mutation_v29_is_witness_unavailable(void *);
uint64_t trnm_generation_native_mutation_v29_construction_error(void *);
/* Busy107 retains; close0/118 consume. Cleanup-only119 permits error inspection
 * and close. The owner and its audit borrow remain live until consumption. */
uint64_t trnm_generation_native_mutation_v29_close(void *);
/* Unchanged GCN1 complete-history read: sequenceBE8 + root64, without Current.
 * Events60/61 retain the actual closed snapshot/checkpoint and V11 state.
 * All failures preserve the complete caller buffer; cap must be at least72. */
uint64_t trnm_generation_native_mutation_v29_checkpoint(
    const unsigned char *, uint64_t, unsigned char *, uint64_t,
    trnm_generation_native_mutation_v29_audit, void *audit_context);
#ifdef __cplusplus
}
#endif
#endif
