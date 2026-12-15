#ifndef TRNM_GENERATION_SQLITE_READBACK_CURRENT_V11_H
#define TRNM_GENERATION_SQLITE_READBACK_CURRENT_V11_H
#include <stdint.h>
/* Thread confined, single live borrower. Callback contexts outlive this owner.
 * Current callback invokes a real authenticated WitnessClient::current.
 * Return byte length80 for LE status0 + BE sequence8 + root64;
 * length8 with a nonzero actual error status otherwise.
 * Authentication remains at that retained boundary.
 */
typedef uint64_t (*trnm_current_v11_callback)(void *, uint8_t *, uint64_t);
typedef void (*trnm_current_v11_audit)(void *, uint64_t, const uint8_t *,
                                     uint64_t, const uint8_t *, uint64_t);
/* GCN1,journal32,configuration100,zero32,path_length_LE4,
 * authority-pinned context64,exact non-NUL path1..512.
 * NULL means malformed input/allocation; original V3 open is not retired.
 * Optional audit is a trusted observer and must not mutate its borrows.
 */
void *trnm_generation_current_v11_new(const uint8_t *, uint64_t,
    trnm_current_v11_callback, void *, trnm_current_v11_audit, void *);
/* Captured id32; output cap>=720; at most6221 bytes.
 * Success0 preserves the complete GRB8 nine-field wire.
 * Unknown108 follows authenticated double history validation; no publication
 * and no additional quarantine.
 */
uint64_t trnm_generation_current_v11_read(void *, const uint8_t *, uint8_t *, uint64_t);
uint64_t trnm_generation_current_v11_is_quarantined(void *);
uint64_t trnm_generation_current_v11_close(void *);
#endif
