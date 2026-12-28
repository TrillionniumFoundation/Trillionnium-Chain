#ifndef TRNM_MEMPOOL_TERMINAL_GC_V1_H
#define TRNM_MEMPOOL_TERMINAL_GC_V1_H
#include <stddef.h>
#include <stdint.h>
#include <string.h>

#define TRNM_TGC_MAX_GROUPS 256u
#define TRNM_TGC_FRAME_BYTES 14408u
#define TRNM_TGC_OUTPUT_BYTES 2072u
#define TRNM_TGC_INVALID UINT32_MAX
#define TRNM_TGC_SHORT (UINT32_MAX - 1u)
#define TRNM_TGC_NATIVE_ABI (UINT32_MAX - 2u)
#define TRNM_TGC_NATIVE_PROTOCOL (UINT32_MAX - 3u)

/* All referenced input arrays must be valid for their declared extents and
 * immutable for the duration of this call. The adapter owns disjoint spans. */
struct trnm_tgc_row {
    uint64_t raw_bytes, expiry, nonce, state_nonce, state_nonce_error;
};
struct trnm_tgc_group {
    uint64_t state;
    size_t count;
    const struct trnm_tgc_row *rows;
};
struct trnm_tgc_request {
    uint64_t height, new_records, new_bytes, max_records, max_bytes;
    size_t count;
    const struct trnm_tgc_group *groups;
};
struct trnm_tgc_decision {
    uint64_t kept_records, kept_bytes;
    size_t eviction_count;
    uint16_t indices[TRNM_TGC_MAX_GROUPS];
};

#ifdef TRNM_TGC_DIRECT_TEST_ABI
/* Only the direct-backend test wrapper packs an ABI status into its high word. */
extern uint64_t trnm_mempool_terminal_gc_hia_v1(
    const void *, uint64_t, void *, uint64_t, void *, uint64_t);
#else
/* The pinned Selfhost production entry returns u32, with no packed status. */
extern uint32_t trnm_mempool_terminal_gc_hia_v1(
    const void *, uint64_t, void *, uint64_t, void *, uint64_t);
#endif

static inline void trnm_tgc_put(uint8_t *p, uint64_t value) {
    for (unsigned k = 0; k < 8; ++k) { p[k] = (uint8_t)value; value >>= 8; }
}
static inline uint64_t trnm_tgc_get(const uint8_t *p) {
    uint64_t value = 0;
    for (unsigned k = 0; k < 8; ++k) value |= (uint64_t)p[k] << (8u * k);
    return value;
}

/* Zero succeeds. 2/3/4 retain STATE_NONCE/POOL_RECORD_LIMIT/POOL_BYTE_LIMIT.
 * Every failure leaves the entire destination object unchanged. */
static inline uint32_t trnm_tgc_decide(const struct trnm_tgc_request *request,
                                     struct trnm_tgc_decision *destination) {
    if (!request || !destination || request->count > TRNM_TGC_MAX_GROUPS ||
        (request->count && !request->groups)) return TRNM_TGC_INVALID;
    uint8_t frame[TRNM_TGC_FRAME_BYTES] = {0};
    uint8_t output[TRNM_TGC_OUTPUT_BYTES];
    memset(output, 0xa5, sizeof(output));
    uint8_t scratch = 0x5a;
    size_t at = 72, records = 0;
    uint64_t bytes = 0;
    trnm_tgc_put(frame, UINT64_C(826492756));
    trnm_tgc_put(frame + 8, request->height);
    trnm_tgc_put(frame + 16, request->new_records);
    trnm_tgc_put(frame + 24, request->new_bytes);
    trnm_tgc_put(frame + 32, request->max_records);
    trnm_tgc_put(frame + 40, request->max_bytes);
    trnm_tgc_put(frame + 48, (uint64_t)request->count);
    for (size_t g = 0; g < request->count; ++g) {
        const struct trnm_tgc_group *group = &request->groups[g];
        if (!group->count || group->count > 16 || !group->rows ||
            group->count > TRNM_TGC_MAX_GROUPS - records) return TRNM_TGC_INVALID;
        trnm_tgc_put(frame + at, group->state);
        trnm_tgc_put(frame + at + 8, (uint64_t)group->count);
        at += 16;
        for (size_t r = 0; r < group->count; ++r) {
            const struct trnm_tgc_row *row = &group->rows[r];
            if (!row->raw_bytes || row->raw_bytes > 2048) return TRNM_TGC_INVALID;
            const uint64_t fields[5] = {row->raw_bytes, row->expiry, row->nonce,
                                        row->state_nonce, row->state_nonce_error};
            for (unsigned k = 0; k < 5; ++k) trnm_tgc_put(frame + at + 8u*k, fields[k]);
            at += 40;
            bytes += row->raw_bytes;
        }
        records += group->count;
    }
    trnm_tgc_put(frame + 56, (uint64_t)records);
    trnm_tgc_put(frame + 64, bytes);
    uint8_t before[TRNM_TGC_FRAME_BYTES];
    memcpy(before, frame, sizeof(frame));
    const uint64_t result = trnm_mempool_terminal_gc_hia_v1(
        frame, (uint64_t)at, output, sizeof(output), &scratch, sizeof(scratch));
    if (memcmp(frame, before, sizeof(frame)) != 0 || scratch != 0x5a)
        return TRNM_TGC_NATIVE_PROTOCOL;
    if (result != 0) {
        for (size_t k = 0; k < sizeof(output); ++k)
            if (output[k] != 0xa5) return TRNM_TGC_NATIVE_PROTOCOL;
    }
    if (result >> 32) return TRNM_TGC_NATIVE_ABI;
    switch ((uint32_t)result) {
        case 0: break;
        case 2: case 3: case 4: case TRNM_TGC_INVALID: case TRNM_TGC_SHORT:
            return (uint32_t)result;
        default: return TRNM_TGC_NATIVE_PROTOCOL;
    }
    const uint64_t count = trnm_tgc_get(output);
    if (count > request->count || count > TRNM_TGC_MAX_GROUPS)
        return TRNM_TGC_NATIVE_PROTOCOL;
    for (size_t k = 24 + 8 * (size_t)count; k < sizeof(output); ++k)
        if (output[k] != 0xa5) return TRNM_TGC_NATIVE_PROTOCOL;
    struct trnm_tgc_decision prepared;
    memset(&prepared, 0, sizeof(prepared));
    prepared.kept_records = trnm_tgc_get(output + 8);
    prepared.kept_bytes = trnm_tgc_get(output + 16);
    prepared.eviction_count = (size_t)count;
    if (prepared.kept_records > records || prepared.kept_bytes > bytes)
        return TRNM_TGC_NATIVE_PROTOCOL;
    for (size_t k = 0; k < prepared.eviction_count; ++k) {
        const uint64_t index = trnm_tgc_get(output + 24 + 8*k);
        if (index >= request->count || (k && index <= prepared.indices[k-1]))
            return TRNM_TGC_NATIVE_PROTOCOL;
        prepared.indices[k] = (uint16_t)index;
    }
    memcpy(destination, &prepared, sizeof(prepared));
    return 0;
}
#endif
