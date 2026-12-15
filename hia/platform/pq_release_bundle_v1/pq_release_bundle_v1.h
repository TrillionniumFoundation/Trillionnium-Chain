#ifndef TRNM_HIA_PQ_RELEASE_BUNDLE_V1_H
#define TRNM_HIA_PQ_RELEASE_BUNDLE_V1_H
#include <stdint.h>
#include "hia/platform/pq_release_rotation/pq_release_rotation.h"
#ifdef __cplusplus
extern "C" {
#endif
/* Additive Linux x86-64 SysV entry over the SAME genuine rotation authority.
 * The authority is exclusively borrowed throughout the synchronous call. All
 * metadata, wire, signature descriptors and signature bytes are immutable live
 * borrows until return. Output is a separate live writable allocation, disjoint
 * from those borrows and every owner allocation. Borrowed owner views expire on
 * mutation. Other operations and destruction must not race this call.
 *
 * wide_bundle is the RBFULL01 typed local ABI, not a network decoder. Public
 * bootstrap/rotation/recovery/current APIs remain the unchanged rotation APIs.
 * There is no input or output representing an independently reusable quorum.
 *
 * Return 0: original unsigned + actual current PQ callback + state acceptance
 * succeeded, the same authority was advanced, and exactly 248 output bytes were
 * written. Bytes 0..167 are the unsigned 168-byte projection; LE u64 role and
 * version occupy 168 and 176; content[32] and checkpoint[32] start at 184 and 216.
 * Nonzero: output and authority are unchanged. Values 1..24 are the existing
 * PqReleaseErrorV1 enumeration order; 103/104/105 are local allocation/argument/
 * internal-native refusals. Allocation-failure equivalence is not claimed.
 *
 * Acceptance supplies no persistence or installation capability. Callers must
 * durably commit the owner before using accepted content for an external effect.
 */
uint64_t trnm_pq_bundle_accept_v1(
    trnm_pq_rotation_value *authority,
    const trnm_pq_transition_value *metadata,
    const trnm_pq_transition_signature *signatures,
    uint64_t signature_count,
    uint64_t observed_at,
    const uint8_t *wide_bundle,
    uint64_t wide_bundle_bytes,
    uint8_t *output,
    uint64_t output_bytes);
#ifdef __cplusplus
}
#endif
#endif
