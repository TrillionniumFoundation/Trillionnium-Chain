#ifndef TRNM_GENERATION_NATIVE_CURRENT_V14_H
#define TRNM_GENERATION_NATIVE_CURRENT_V14_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Effects are the original v13 physical actions: actual clock, entropy,
 * signing/self-verification, transport and signature verification.
 * No authenticated checkpoint or protocol acceptance decision is an effect. */
typedef uint64_t (*trnm_generation_native_current_v14_effect)(
    void *, uint64_t, const unsigned char *, uint64_t,
    unsigned char *, uint64_t);
typedef void (*trnm_generation_native_current_v14_audit)(
    void *, uint64_t, const unsigned char *, uint64_t,
    const unsigned char *, uint64_t);
/* GC14 + LE32 GCN1 length + LE32(132) + LE32(0), then the original
 * GCN1 constructor and original WCN1 constructor. Authority construction
 * and independent binding pinning remain the actual retained APIs.
 * Both inputs must derive from the same independently authenticated
 * generation context. This structural wrapper does not authenticate them.
 * Thread confined: one live borrower; callbacks and image outlive close.
 * Audit is a trusted synchronous read-only borrow. Events 1000+N come
 * from the real v13 owner; other events come from the real v11 owner. */
void *trnm_generation_native_current_v14_new(
    const unsigned char *, uint64_t,
    trnm_generation_native_current_v14_effect, void *,
    trnm_generation_native_current_v14_audit, void *);
/* Original GRB8 readback; exactly the original v11 return and output rules.
 * The opaque owner privately invokes v13 Current through the HIA bridge.
 * No caller-supplied Current callback or nested owner handle is accepted. */
uint64_t trnm_generation_native_current_v14_read(
    void *, const unsigned char *, unsigned char *, uint64_t);
uint64_t trnm_generation_native_current_v14_is_quarantined(void *);
uint64_t trnm_generation_native_current_v14_is_witness_unavailable(void *);
/* Closes readback first, then Current; clears/frees the composition last.
 * After success the handle is invalid. A refusal retains remaining owners. */
uint64_t trnm_generation_native_current_v14_close(void *);
#ifdef __cplusplus
}
#endif
#endif
