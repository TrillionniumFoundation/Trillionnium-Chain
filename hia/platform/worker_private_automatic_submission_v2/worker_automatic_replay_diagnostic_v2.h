#ifndef TRNM_WORKER_AUTOMATIC_REPLAY_DIAGNOSTIC_V2_H
#define TRNM_WORKER_AUTOMATIC_REPLAY_DIAGNOSTIC_V2_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Input retains the unchanged WARPQ001 request representation. This is a new
 * private, pure-value v2 boundary; it does not access a path or acquire locks.
 * All spans are live caller-owned allocations and disjoint. Input and scratch
 * are immutable. Output capacity must be at least history_bytes + 320, checked
 * after the original argument/LF/whole-history UTF-8 guards.
 *
 * Status 0 publishes WARPD002 + decision:u64 + salt[64] (exactly 80 bytes).
 * Status 8 publishes WARDS002, total_bytes:u64, physical_row:u64,
 * history_row_offset:u64, row_bytes:u64, history_bytes:u64,
 * decoded_string_bytes:u64, active_field:u64 (64-byte header), followed by
 * the unchanged WJSUBD01 256-byte diagnostic, followed by exactly the already
 * decoded unexpected string bytes when its kind is 6 (including Some empty).
 * Row offsets and lengths exclude LF and one trailing CR as str::lines does.
 * Statuses other than 0 and 8 preserve all output and scratch bytes.
 * Output beyond the actual published extent is preserved for every status.
 * Low 32 return bits are the original replay status; high 32 must be zero.
 *
 * No pointer survives the call: this pure entry copies diagnostic data while
 * the original decoder scratch remains live. Complete OS-owner diagnostics
 * and any separately owned mmap/release API are not implemented by this ABI.
 */
uint64_t trnm_worker_automatic_replay_diagnostic_v2(
    const unsigned char *request, uint64_t request_bytes,
    unsigned char *output, uint64_t output_capacity,
    unsigned char *scratch, uint64_t scratch_capacity);
#ifdef __cplusplus
}
#endif
#endif
