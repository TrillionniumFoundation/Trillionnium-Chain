#ifndef TRNM_WORKER_CLOCK_V1_H
#define TRNM_WORKER_CLOCK_V1_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Caller owns at least 64 writable bytes; valid pointers are a precondition.
 * All eight little-endian words are published before return:
 * [WWCLKR01, phase, status, raw_seconds, raw_nanoseconds, millis_low,
 *  millis_high, HIA_entry_status]. Phases 1/2/3 mean clock/conversion/complete.
 * Status zero publishes full u128 milliseconds. Negative epoch returns zero.
 * (6<<32)|errno is an explicit OS refusal, never a successful zero timestamp;
 * the original Rust panic/unwind boundary remains separately required.
 * (7<<32)|1 is an invalid platform/conversion invariant; (4<<32)|1 is null ABI.
 * The low/high words are a timestamp only when the returned status is zero.
 * Thread safety follows clock_gettime; this owner has no shared mutable state.
 */
uint64_t trnm_worker_now_ms_v1(unsigned char result[64]);
#ifdef __cplusplus
}
#endif
#endif
