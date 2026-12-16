#ifndef TRNM_WITNESS_PHYSICAL_RESULT_V23_H
#define TRNM_WITNESS_PHYSICAL_RESULT_V23_H
#include <stdint.h>

enum trnm_witness_physical_result_v23_kind {
    TRNM_WR23_COMPLETE = 0,
    TRNM_WR23_DEADLINE = 1,
    TRNM_WR23_EOF = 2,
    TRNM_WR23_WRITE_ZERO = 3,
    TRNM_WR23_OS_ERROR = 4,
    TRNM_WR23_NOT_CALLED = 255
};
enum trnm_witness_physical_result_v23_phase {
    TRNM_WR23_NONE = 0,
    TRNM_WR23_WRITE = 1,
    TRNM_WR23_READ = 2,
    TRNM_WR23_FINISHED = 3
};

/* Fresh ABI declaration for a future mechanical owned adapter. This header
 * does not claim that the existing V17 owner has adopted this callback.
 * The owner supplies request3554, an immutable-epoch absolute deadline, a
 * private reply span3481 and a private result initialized to NOT_CALLED.
 * The callback records actual bytes transferred and an actual completion
 * clock. It never decides the Witness client's availability or CAS fence.
 * Partial reply bytes remain in the private span and are never authenticated
 * observations. No pointer ownership is transferred through this descriptor.
 * Linux EINTR/EAGAIN remain retries, not terminal OS_ERROR values. */
typedef struct {
    uint64_t kind;
    uint64_t phase;
    uint64_t errno_value;
    uint64_t sent_bytes;
    uint64_t received_bytes;
    uint64_t observed_ns;
} trnm_witness_physical_result_v23;
typedef void (*trnm_witness_transport_v23)(
    void *context, const unsigned char *request, uint64_t request_bytes,
    uint64_t until_ns, unsigned char *reply, uint64_t reply_capacity,
    trnm_witness_physical_result_v23 *result);

/* The HIA decision is serialized as ten little-endian u64 fields, then at
 * most 3481 untrusted complete reply bytes. Return198 means another native
 * action is required: action4 transport or action5 authentication. It is never
 * an authenticated Current/CAS success. A caller must latch unavailable_after
 * and requires_cas_reconciliation monotonically; neither clears a prior fence.
 * Concrete syscall ownership, adapter admission and full owned composition
 * are deliberately not claimed by this independently executable HIA unit. */
typedef struct {
    uint64_t code;
    uint64_t unavailable_after;
    uint64_t requires_cas_reconciliation;
    uint64_t next_native_action;
    uint64_t kind;
    uint64_t errno_value;
    uint64_t phase;
    uint64_t sent_bytes;
    uint64_t received_bytes;
    uint64_t complete_reply_bytes;
} trnm_witness_physical_decision_v23;

#endif
