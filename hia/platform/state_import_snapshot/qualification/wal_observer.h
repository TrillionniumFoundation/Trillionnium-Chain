#ifndef TRNM_SNAPSHOT_QUALIFICATION_WAL_OBSERVER_H
#define TRNM_SNAPSHOT_QUALIFICATION_WAL_OBSERVER_H
#include <stdint.h>

/* Test-only synchronous observation. phase=0 precedes the real call, phase=1
 * follows it. Before: response=NULL, required=0. After: required is the exact
 * real return; response is NULL when required exceeds capacity or is a bridge
 * sentinel. NULL therefore exposes zero readable response bytes.
 * Inputs and response are observation-only. The callback returns no decision.
 */
typedef void (*trnm_snapshot_wal_observer)(
    uint64_t phase, uint64_t operation, const unsigned char *request,
    uint64_t request_bytes, const unsigned char *response,
    uint64_t required_response_bytes, uint64_t response_capacity);

/* Install before any invocation. Do not replace the callback until all calls
 * have ended. Keep it alive, and never reenter an already borrowed owner. */
void trnm_snapshot_wal_observer_set(trnm_snapshot_wal_observer observer);
#endif
