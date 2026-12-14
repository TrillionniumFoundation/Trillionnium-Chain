#ifndef TRNM_WORKER_JOURNAL_ACK_APPEND_V2_H
#define TRNM_WORKER_JOURNAL_ACK_APPEND_V2_H
#include "../worker_journal_append_v2/worker_journal_append_v2.h"
#ifdef __cplusplus
extern "C" {
#endif
/* WJACKR01 packet or WJAFB01 borrowed fields have their unchanged v1 layouts.
 * Native time acquisition precedes Ack buffer allocation in the borrowed API.
 * Result is WJAAO02 plus the unchanged clock diagnostics and WJAPP02 result.
 * Output spans must be disjoint from all inputs and each other. The shared
 * diagnostic ownership and checked-release rules are declared above. */
uint64_t trnm_worker_journal_append_ack_v2(const uint8_t *, size_t,
    const uint8_t *, size_t, uint64_t result[20], void **diagnostic_owner);
uint64_t trnm_worker_journal_append_ack_borrowed_v2(const uint8_t *, size_t,
    const uint8_t *, size_t, uint64_t result[20], void **diagnostic_owner);
#ifdef __cplusplus
}
#endif
#endif
