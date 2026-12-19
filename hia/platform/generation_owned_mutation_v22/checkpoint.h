#ifndef TRNM_GENERATION_CHECKPOINT_V22_H
#define TRNM_GENERATION_CHECKPOINT_V22_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef void (*trnm_generation_mutation_v22_checkpoint_audit)(
    void *, uint64_t, const unsigned char *, uint64_t, const unsigned char *, uint64_t);
/* Real complete-history GCN1 read. Success publishes sequenceBE8 + root64.
 * It does not authenticate Current, initialize a journal or grant authority.
 * cap>=72; every refusal preserves the entire caller buffer. Optional audit
 * is a synchronous read-only borrow: event60 snapshot1048576, event61 point72,
 * each with the unchanged V11 state65536. Context outlives this call only.
 */
uint64_t trnm_generation_owned_mutation_v22_checkpoint(
    const unsigned char *, uint64_t, unsigned char *, uint64_t,
    trnm_generation_mutation_v22_checkpoint_audit, void *audit_context);
#ifdef __cplusplus
}
#endif
#endif
