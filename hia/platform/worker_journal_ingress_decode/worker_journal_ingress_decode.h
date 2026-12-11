#ifndef TRNM_WORKER_JOURNAL_INGRESS_DECODE_V1_H
#define TRNM_WORKER_JOURNAL_INGRESS_DECODE_V1_H
#include <stddef.h>
#include <stdint.h>
/* Private f0 entry: all spans must be live, disjoint caller-owned buffers.
 * Result and scratch capacities are each input length + 2048 or greater.
 * RAX low 32 bits: status; high 32 bits: compiler ABI status (must be zero).
 * Status 0 publishes WJINGD01 header then one complete WJINGE01 record.
 * Header words 12/13 provide the borrowed wire offset/length; word 14 is 1.
 * Nonzero parsing status publishes a 256-byte diagnostic header.
 * Status 100 preserves both writable spans and publishes no header. */
typedef uint64_t (*trnm_worker_journal_ingress_decode_entry_v1)(
    const uint8_t *, size_t, uint8_t *, size_t, uint8_t *, size_t);
enum {
    TRNM_INGRESS_DECODE_HEADER_BYTES_V1 = 256,
    TRNM_INGRESS_DECODE_PRIVATE_BYTES_V1 = 2048,
    TRNM_INGRESS_DECODE_CAPACITY_REFUSAL_V1 = 100
};
#endif
