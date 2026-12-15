#ifndef TRNM_HIA_PQ_RELEASE_PREPARED_OWNER_V2_H
#define TRNM_HIA_PQ_RELEASE_PREPARED_OWNER_V2_H

#include "../pq_release_bundle_v1/pq_release_bundle_v1.h"

#ifdef __cplusplus
extern "C" {
#endif

/* This profile owns fresh, private in-memory handle namespaces. All handles
 * passed to its inherited public APIs must originate in this same image.
 * Signed messages and persisted event formats retain their original domains.
 * Ordinary acceptance, bundle acceptance, rotation and recovery use privately
 * owned derived-key caches. No cache or verification result can be supplied.
 */

/* Read-only diagnostic copy of derived public-key data. The destination is
 * caller-owned, disjoint storage. The authority is immutably borrowed; mutation
 * and destruction cannot overlap this call. The result contains a 24-byte
 * header (format version, root generation, key count), then key-ID[32] and the
 * 36,992-byte derived public-key cache for each actual map slot. It contains no
 * signature result, authorization capability or secret key. A short buffer
 * returns 102 and publishes no bytes; successful copying returns zero.
 */
uint64_t trnm_pq_prepared_map_snapshot_v1(
    const trnm_pq_rotation_value *, uint8_t *, uint64_t);

/* Read-only normal-lifetime diagnostic. Only initial material or an initial
 * authority from this same image is accepted. It validates the actual map,
 * all slot/cache/verifier/generation bindings and prepared public headers,
 * then returns the real map reference count. Invalid values return zero.
 * This value cannot authorize a signature or import any prepared state.
 */
uint64_t trnm_pq_prepared_material_references_v2(const trnm_pq_release_value *);

#ifdef __cplusplus
}
#endif
#endif
