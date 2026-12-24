/* Private immutable derived-key ownership. Policy and signature equations are
 * evaluated in actual HIA programs. This file allocates private cache storage,
 * binds it to the real native map, and marshals exact borrowed bytes. */
#include "prepared_owner.h"
#include <limits.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

_Static_assert(sizeof(void *) == 8 && SIZE_MAX == UINT64_MAX,
               "This owner is Linux x86-64 only");

#define PRIVATE __attribute__((visibility("hidden")))
#define PUBLIC __attribute__((visibility("default")))
#define MAP_TAG UINT64_C(0x313050414d353650)
#define CACHE_TAG UINT64_C(0x3130434143353650)

enum {
    MAP_BYTES = 3968, MAP_IDS = 656, MAP_ROLES = 3216,
    MAP_GENERATION = 3296, MAP_TAG_AT = 3304, MAP_CACHE = 3328,
    MAP_MAX = 80, CACHE_BYTES = 36992, WORK_BYTES = 32768,
    SPKI_BYTES = 1974, SIG_BYTES = 3309, MESSAGE_MAX = 184,
    QUORUM_HEADER = 232, KEY_ROW = 2006, SIG_ROW = 4130,
};

typedef uint64_t hia_unit(const uint8_t *, uint64_t, uint8_t *, uint64_t,
                          uint8_t *, uint64_t);
extern PRIVATE hia_unit trnm_bundle_v1_cache_prepare;
extern PRIVATE hia_unit trnm_bundle_v1_cached_verify;
extern PRIVATE hia_unit trnm_bundle_v1_selection;

struct cache {
    uint64_t magic;
    const void *map;
    const trnm_pq_value *verifier;
    uint64_t slot;
    uint64_t generation;
    uint8_t prepared[CACHE_BYTES];
};

struct cache_result { uint64_t status; struct cache *value; };

static uint64_t read64(const void *base, size_t offset) {
    uint64_t value;
    memcpy(&value, (const uint8_t *)base + offset, sizeof value);
    return value;
}

static void *pointer_at(const void *base, size_t offset) {
    void *value;
    memcpy(&value, (const uint8_t *)base + offset, sizeof value);
    return value;
}

static void put64(void *base, size_t offset, uint64_t value) {
    memcpy((uint8_t *)base + offset, &value, sizeof value);
}

static int disjoint(const void *a, size_t n, const void *b, size_t m) {
    uintptr_t first = (uintptr_t)a, second = (uintptr_t)b;
    return first <= UINTPTR_MAX - n && second <= UINTPTR_MAX - m &&
           (first + n <= second || second + m <= first);
}

static void clear(void *pointer, size_t size) {
    volatile uint8_t *bytes = pointer;
    while (size--) *bytes++ = 0;
}

static int valid_map(const void *map) {
    return map && read64(map, MAP_TAG_AT) == MAP_TAG &&
           read64(map, 0) != 0 && read64(map, 8) <= MAP_MAX &&
           read64(map, MAP_GENERATION) != 0;
}

static struct cache *slot_cache(const void *map, uint64_t slot) {
    if (!valid_map(map) || slot >= read64(map, 8)) return NULL;
    struct cache *cache = pointer_at(map, MAP_CACHE + (size_t)slot * 8);
    if (!cache || cache->magic != CACHE_TAG || cache->map != map ||
        cache->slot != slot || cache->generation != read64(map, MAP_GENERATION) ||
        cache->verifier != pointer_at(map, 16 + (size_t)slot * 8)) return NULL;
    return cache;
}

/* Called while validate_root exclusively owns the unpublished map. Its current
 * count is the next slot; the verifier remains in the caller's cleanup slot
 * until this operation returns an independent complete cache. */
PRIVATE struct cache_result trnm_prepared_cache_new(
    const trnm_pq_value *verifier, const void *map, uint64_t slot, uint64_t generation) {
    struct cache_result result = {105, NULL};
    if (!valid_map(map) || slot != read64(map, 8) || slot >= MAP_MAX ||
        generation != read64(map, MAP_GENERATION) || trnm_pq_kind(verifier) != TRNM_PQ_VERIFIER)
        return result;
    trnm_pq_view spki = trnm_pq_key_public_spki(verifier);
    trnm_pq_view key_id = trnm_pq_key_public_key_id(verifier);
    if (spki.size != SPKI_BYTES || key_id.size != 32 || !spki.data || !key_id.data)
        return result;
    struct cache *cache = calloc(1, sizeof *cache);
    if (!cache) { result.status = 103; return result; }
    uint8_t packet[40 + SPKI_BYTES], work[WORK_BYTES] = {0};
    memcpy(packet, "P65PREP1", 8);
    memcpy(packet + 8, key_id.data, 32);
    memcpy(packet + 40, spki.data, SPKI_BYTES);
    uint64_t code = trnm_bundle_v1_cache_prepare(
        packet, sizeof packet, cache->prepared, CACHE_BYTES, work, sizeof work);
    clear(packet, sizeof packet);
    clear(work, sizeof work);
    if (code) {
        clear(cache, sizeof *cache);
        free(cache);
        return result;
    }
    cache->magic = CACHE_TAG;
    cache->map = map;
    cache->verifier = verifier;
    cache->slot = slot;
    cache->generation = generation;
    result.status = 0;
    result.value = cache;
    return result;
}

/* Only the final map release reaches this function, before the paired verifier
 * is destroyed. A failed construction never publishes a partial cache. */
PRIVATE void trnm_prepared_cache_drop(struct cache *cache) {
    if (!cache) return;
    clear(cache, sizeof *cache);
    free(cache);
}

/* Zero means that actual cached HIA equations accepted this exact message.
 * One means ordinary signature rejection; 105 denotes private ABI failure.
 * There is no stored successful-signature observation or supplied success bit. */
PRIVATE uint64_t trnm_prepared_map_verify(
    const void *map, const trnm_pq_value *verifier,
    const uint8_t *message, uint64_t message_size,
    const uint8_t *signature, uint64_t signature_size) {
    if (!valid_map(map) || !verifier || !message || !signature ||
        (message_size != 94 && message_size != MESSAGE_MAX) || signature_size != SIG_BYTES)
        return 105;
    uint64_t slot = 0, count = read64(map, 8);
    while (slot < count && pointer_at(map, 16 + (size_t)slot * 8) != verifier) ++slot;
    struct cache *cache = slot_cache(map, slot);
    if (!cache) return 105;
    trnm_pq_view key_id = trnm_pq_key_public_key_id(verifier);
    if (key_id.size != 32 || !key_id.data ||
        memcmp(key_id.data, (const uint8_t *)map + MAP_IDS + (size_t)slot * 32, 32)) return 105;
    uint8_t packet[56 + SIG_BYTES + MESSAGE_MAX], work[WORK_BYTES] = {0};
    memcpy(packet, "P65VRFY1", 8);
    memcpy(packet + 8, key_id.data, 32);
    put64(packet, 40, signature_size);
    put64(packet, 48, message_size);
    memcpy(packet + 56, signature, SIG_BYTES);
    memcpy(packet + 56 + SIG_BYTES, message, (size_t)message_size);
    uint64_t code = trnm_bundle_v1_cached_verify(cache->prepared, CACHE_BYTES,
        packet, 56 + SIG_BYTES + message_size, work, sizeof work);
    clear(packet, sizeof packet);
    clear(work, sizeof work);
    if (!code) return 0;
    if (code >> 32 || code == 9 || code == 100 || code == 102) return 105;
    return 1;
}

/* HIA first performs the unchanged ordered callback preflight. Its private
 * selected-key offsets route each signature to the same live root map slot.
 * Selection alone can never authorize: every row invokes cached HIA equations
 * before the same-call bundle continuation is permitted to publish. */
PRIVATE uint64_t trnm_prepared_callback_verify(
    const void *map, const uint8_t *quorum, uint64_t size, uint8_t *work, uint64_t work_size) {
    if (!valid_map(map) || !quorum || size < QUORUM_HEADER) return 105;
    uint8_t selected[128] = {0};
    uint64_t code = trnm_bundle_v1_selection(quorum, size, selected, sizeof selected,
                                             work, work_size);
    if (code) return code;
    uint64_t keys = (uint64_t)quorum[0] | (uint64_t)quorum[1] << 8;
    uint64_t signatures = (uint64_t)quorum[2] | (uint64_t)quorum[3] << 8;
    uint64_t start = read64(map, MAP_ROLES + 16), count = read64(map, MAP_ROLES + 24);
    if (keys != count || keys > 16 || signatures > 16 ||
        start > read64(map, 8) || count > read64(map, 8) - start ||
        read64(quorum, 40) != read64(map, MAP_GENERATION)) return 105;
    for (uint64_t i = 0; i < signatures; ++i) {
        uint64_t offset = read64(selected, (size_t)i * 8);
        if (offset < QUORUM_HEADER + 32 || (offset - QUORUM_HEADER - 32) % KEY_ROW) return 105;
        uint64_t relative = (offset - QUORUM_HEADER - 32) / KEY_ROW;
        if (relative >= count || offset > size || SPKI_BYTES > size - offset) return 105;
        uint64_t slot = start + relative;
        const trnm_pq_value *verifier = pointer_at(map, 16 + (size_t)slot * 8);
        trnm_pq_view spki = trnm_pq_key_public_spki(verifier);
        if (spki.size != SPKI_BYTES || !spki.data ||
            memcmp(spki.data, quorum + offset, SPKI_BYTES) ||
            memcmp((const uint8_t *)map + MAP_IDS + (size_t)slot * 32, quorum + offset - 32, 32))
            return 105;
        uint64_t signature_at = QUORUM_HEADER + keys * KEY_ROW + i * SIG_ROW + 34;
        if (signature_at > size || SIG_BYTES > size - signature_at) return 105;
        code = trnm_prepared_map_verify(map, verifier, quorum + 48, MESSAGE_MAX,
                                        quorum + signature_at, SIG_BYTES);
        if (code) return code;
    }
    return 0;
}

/* Immutable diagnostic public data copy. The snapshot cannot be imported and
 * cannot supply authorization, a cache, or a successful equation to any API. */
PUBLIC uint64_t trnm_pq_prepared_map_snapshot_v1(
    const trnm_pq_rotation_value *authority, uint8_t *output, uint64_t capacity) {
    if (trnm_pq_rotation_kind(authority) != TRNM_ROTATION_AUTHORITY) return 104;
    const void *transition = pointer_at(authority, 32);
    const void *initial = pointer_at(transition, 32);
    const void *map = pointer_at(initial, 40);
    if (!valid_map(map)) return 105;
    uint64_t count = read64(map, 8), total = 24 + count * (32 + CACHE_BYTES);
    if (capacity < total) return 102;
    if (!output || !disjoint(output, (size_t)total, authority, 131136) ||
        !disjoint(output, (size_t)total, transition, 164352) ||
        !disjoint(output, (size_t)total, initial, 256) ||
        !disjoint(output, (size_t)total, map, MAP_BYTES)) return 104;
    for (uint64_t slot = 0; slot < count; ++slot) {
        struct cache *cache = slot_cache(map, slot);
        if (!cache) return 105;
        if (!disjoint(output, (size_t)total, cache, sizeof *cache)) return 104;
    }
    put64(output, 0, 1);
    put64(output, 8, read64(map, MAP_GENERATION));
    put64(output, 16, count);
    for (uint64_t slot = 0; slot < count; ++slot) {
        struct cache *cache = slot_cache(map, slot);
        uint8_t *row = output + 24 + slot * (32 + CACHE_BYTES);
        memcpy(row, (const uint8_t *)map + MAP_IDS + slot * 32, 32);
        memcpy(row + 32, cache->prepared, CACHE_BYTES);
    }
    return 0;
}
