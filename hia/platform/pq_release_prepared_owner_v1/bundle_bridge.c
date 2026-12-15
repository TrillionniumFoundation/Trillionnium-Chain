/* Typed lifetime/owner bridge. All unsigned validation, canonical hashing,
 * signature-set ordering, actual PQ equations and state admission run in the
 * private linked HIA units. Private offsets are bound to frozen source bytes.
 * No ordinary accept call, external callback or supplied verification flag is
 * involved. This is an in-memory owner operation, not a durable commit.
 */
#include "prepared_owner.h"
#include <limits.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

_Static_assert(sizeof(void *) == 8 && SIZE_MAX == UINT64_MAX,
               "This private layout is Linux x86-64 only");

#define PRIVATE __attribute__((visibility("hidden")))
typedef uint64_t hia_unit(const uint8_t *, uint64_t, uint8_t *, uint64_t,
                          uint8_t *, uint64_t);
extern PRIVATE hia_unit trnm_bundle_v1_unsigned;
extern PRIVATE hia_unit trnm_bundle_v1_identity;
extern PRIVATE hia_unit trnm_bundle_v1_locator;
extern PRIVATE hia_unit trnm_bundle_v1_message;
extern PRIVATE uint64_t trnm_prepared_callback_verify(const void *, const uint8_t *,
                                                        uint64_t, uint8_t *, uint64_t);
extern PRIVATE hia_unit trnm_bundle_v1_state;
extern PRIVATE hia_unit trnm_bundle_v1_guard;

enum {
    R_INNER = 32, R_BYTES = 131136,
    T_HEADER = 64, A_INITIAL = 32, A_TIME = 56, A_EVENTS = 64,
    A_HISTORY_COUNT = 72, A_CHECKPOINT = 80, A_ROOT_DIGEST = 112,
    A_GENERATION = 144, A_EXPIRY = 152, A_NETWORK = 160,
    A_VERSIONS = 192, A_CURRENT = 256, A_HISTORY = 512, A_BYTES = 164352,
    I_ROOT = 32, I_HEADER = 256, ROOT_NODE_OFFSET = 72,
    STATE_FIXED = 334, HISTORY_ROW = 33, HISTORY_MAX = 4096,
    SIG_BYTES = 3309, SIG_ROW = 4130, SIG_MAX = 16,
    KEY_BYTES = 1974, KEY_ROW = 2006, QUORUM_HEAD = 232,
    NATIVE_WORK = 32896, RESULT_BYTES = 248,
};

struct frame {
    uint64_t artifacts, packages, required, inputs;
    size_t fixed;
};

struct transient {
    uint8_t bundle[168];
    uint8_t identity[33];
    uint8_t digest[32];
    uint8_t proposal[64];
    uint8_t root_digest[32];
    uint8_t metadata[176];
    uint8_t message[184];
    uint8_t message_again[184];
    uint8_t result[RESULT_BYTES];
    uint8_t binding[201];
    uint8_t storage[];
};

static uint64_t le64(const uint8_t *p) {
    uint64_t value = 0;
    for (unsigned i = 0; i < 8; ++i) value |= (uint64_t)p[i] << (8U * i);
    return value;
}

static void put64(uint8_t *p, uint64_t value) {
    for (unsigned i = 0; i < 8; ++i) p[i] = (uint8_t)(value >> (8U * i));
}

static void put16(uint8_t *p, uint64_t value) {
    p[0] = (uint8_t)value;
    p[1] = (uint8_t)(value >> 8);
}

static uint8_t *pointer_at(const uint8_t *owner, size_t offset) {
    uint8_t *result;
    memcpy(&result, owner + offset, sizeof result);
    return result;
}

static int disjoint(const void *a, size_t n, const void *b, size_t m) {
    uintptr_t first = (uintptr_t)a, second = (uintptr_t)b;
    return first <= UINTPTR_MAX - n && second <= UINTPTR_MAX - m &&
           (first + n <= second || second + m <= first);
}

static int rows(size_t extent, size_t *at, uint64_t count, size_t width) {
    if (*at > extent || count > (extent - *at) / width) return 0;
    *at += (size_t)count * width;
    return 1;
}

/* Structural marshaling only; the original value rules are still checked by
 * HIA after the original outer role/content and current-role checks. */
static int decode_frame(const uint8_t *wire, size_t size, struct frame *f) {
    if (size < 1427 || memcmp(wire + 1067, "RBFULL01", 8) != 0) return 0;
    f->artifacts = le64(wire + 1075);
    f->packages = le64(wire + 1083);
    f->required = le64(wire + 1091);
    f->inputs = le64(wire + 1099);
    size_t at = 1107;
    if (!rows(size, &at, f->artifacts, 877) ||
        !rows(size, &at, f->packages, 1351) ||
        !rows(size, &at, f->required, 772)) return 0;
    f->fixed = at;
    return rows(size, &at, 1, 320) && rows(size, &at, f->inputs, 578) && at == size;
}

/* The original owner contains a unique append-only array of role/content pairs.
 * It is not an externally supplied state snapshot. The private HIA state unit
 * accepts this physical order and performs the original complete membership
 * checks, including entries after another role's entry. */
static void state_projection(uint8_t *out, const uint8_t *a,
                             const uint8_t *m, uint64_t now, size_t count) {
    out[0] = (uint8_t)le64(m + 32);
    memcpy(out + 1, m, 32);
    memcpy(out + 33, m + 40, 24);
    memcpy(out + 57, m + 64, 32);
    out[89] = (uint8_t)le64(m + 96);
    memcpy(out + 90, m + 104, 32);
    memcpy(out + 122, m + 136, 32);
    out[154] = (uint8_t)le64(m + 168);
    memcpy(out + 155, a + A_CHECKPOINT, 32);
    memcpy(out + 187, a + A_NETWORK, 32);
    memcpy(out + 219, a + A_GENERATION, 8);
    memcpy(out + 227, a + A_EXPIRY, 8);
    memcpy(out + 235, a + A_CHECKPOINT, 32);
    out[267] = (uint8_t)le64(a + A_CURRENT);
    memcpy(out + 268, a + A_CURRENT + 24, 32);
    memcpy(out + 300, a + A_VERSIONS, 8);
    memcpy(out + 308, a + A_TIME, 8);
    put64(out + 316, now);
    memcpy(out + 324, a + A_EVENTS, 8);
    put16(out + 332, count);
    for (size_t i = 0; i < count; ++i) {
        out[STATE_FIXED + i * HISTORY_ROW] = (uint8_t)le64(a + A_HISTORY + i * 40);
        memcpy(out + STATE_FIXED + i * HISTORY_ROW + 1, a + A_HISTORY + i * 40 + 8, 32);
    }
}

static uint64_t state_error(uint64_t code) {
    switch (code) {
        case 0: return 0;
        case 201: return 18;
        case 202: return 9;
        case 203: return 10;
        case 204: return 11;
        case 205: return 12;
        case 206: return 14;
        case 207: return 15;
        case 208: return 16;
        default: return 105;
    }
}

/* The retained observation is lexical to this operation. It owns the exact
 * canonical message and copied public signature bytes. No caller can provide
 * it, and no pointer to it escapes. Comparing against the same live borrows
 * mirrors the original private consume step before any owner publication. */
static void consume_projection(uint8_t *out, const struct transient *w,
                          const uint8_t *a, const uint8_t *m,
                          const trnm_pq_transition_signature *signatures,
                          size_t count, const uint8_t *packed) {
    out[0] = 3;
    put64(out + 1, count);
    memcpy(out + 9, w->root_digest, 32);
    memcpy(out + 41, a + A_ROOT_DIGEST, 32);
    memcpy(out + 73, w->message, 184);
    memcpy(out + 257, w->message_again, 184);
    memcpy(out + 441, w->metadata + 32, 8);
    memcpy(out + 449, m + 32, 8);
    for (size_t i = 0; i < count; ++i) {
        const uint8_t *row = packed + 2 + i * SIG_ROW;
        uint8_t *expected = out + 457 + i * 6698;
        uint8_t *actual = expected + 3349;
        memcpy(expected, row, 32);
        put64(expected + 32, SIG_BYTES);
        memcpy(expected + 40, row + 34, SIG_BYTES);
        memcpy(actual, signatures[i].key_id, 32);
        put64(actual + 32, signatures[i].signature_size);
        memcpy(actual + 40, signatures[i].signature, SIG_BYTES);
    }
}

/* No allocation, HIA call, verification or other fallible action remains here.
 * Set insertion preserves the unchanged owner's physical history format. */
static void publish(uint8_t *a, const uint8_t *m, const struct transient *w,
                    uint64_t now, size_t count, uint8_t *output) {
    memcpy(a + A_VERSIONS, m + 48, 8);
    put64(a + A_CURRENT, 1);
    memcpy(a + A_CURRENT + 8, m + 40, 8);
    memcpy(a + A_CURRENT + 16, m + 56, 8);
    memcpy(a + A_CURRENT + 24, m + 136, 32);
    if (w->proposal[32] == 0) {
        put64(a + A_HISTORY + count * 40, 1);
        memcpy(a + A_HISTORY + count * 40 + 8, m + 136, 32);
        put64(a + A_HISTORY_COUNT, count + 1);
    }
    memcpy(a + A_CHECKPOINT, w->proposal, 32);
    put64(a + A_TIME, now);
    put64(a + A_EVENTS, le64(a + A_EVENTS) + 1);
    memcpy(output, w->result, RESULT_BYTES);
}

__attribute__((visibility("default")))
uint64_t trnm_pq_bundle_accept_v1(
    trnm_pq_rotation_value *authority,
    const trnm_pq_transition_value *metadata,
    const trnm_pq_transition_signature *signatures,
    uint64_t signature_count, uint64_t observed_at,
    const uint8_t *wire, uint64_t extent, uint8_t *output, uint64_t capacity) {
    if (!wire || !output || extent > PTRDIFF_MAX || capacity < RESULT_BYTES ||
        trnm_pq_rotation_kind(authority) != TRNM_ROTATION_AUTHORITY ||
        trnm_pq_transition_kind(metadata) != TRNM_TRANSITION_METADATA) return 104;
    uint8_t *rotation = (uint8_t *)authority;
    uint8_t *a = pointer_at(rotation, R_INNER);
    if (trnm_pq_transition_kind((const trnm_pq_transition_value *)a) !=
        TRNM_TRANSITION_AUTHORITY) return 105;
    const uint8_t *m = (const uint8_t *)metadata + T_HEADER;
    if (!disjoint(output, RESULT_BYTES, wire, (size_t)extent) ||
        !disjoint(output, RESULT_BYTES, rotation, R_BYTES) ||
        !disjoint(output, RESULT_BYTES, a, A_BYTES) ||
        !disjoint(output, RESULT_BYTES, metadata, T_HEADER + 176)) return 104;
    struct frame f;
    if (!decode_frame(wire, (size_t)extent, &f)) return 104;
    const uint8_t *initial = pointer_at(a, A_INITIAL);
    const uint8_t *root = pointer_at(initial, I_ROOT);
    const uint64_t role_offset = le64(root + ROOT_NODE_OFFSET);
    uint8_t outer[81] = {0}, unused_output[1] = {0}, unused_work[1] = {0};
    memcpy(outer + 1, m + 32, 8);
    memcpy(outer + 9, m + 136, 32);
    memcpy(outer + 41, wire + f.fixed + 288, 32);
    put64(outer + 73, role_offset);
    uint64_t outer_code = trnm_bundle_v1_guard(outer, sizeof outer,
                                             unused_output, 0, unused_work, 0);
    if (outer_code) return outer_code;
    const uint8_t *role = root + I_HEADER + role_offset;
    const uint64_t keys = le64(role + 2);
    const uint64_t history = le64(a + A_HISTORY_COUNT);
    if (keys == 0 || keys > 16 || history > HISTORY_MAX) return 105;
    uint64_t largest = f.artifacts > f.packages ? f.artifacts : f.packages;
    if (f.inputs > largest) largest = f.inputs;
    if (largest > (SIZE_MAX - 3232) / 48) return 104;
    size_t scratch_size = 3232 + 48 * (size_t)largest;
    if (scratch_size < NATIVE_WORK) scratch_size = NATIVE_WORK;
    const size_t packed_count = signature_count <= SIG_MAX ? (size_t)signature_count : 0;
    const size_t state_size = STATE_FIXED + HISTORY_ROW * (size_t)history;
    const size_t packed_size = 2 + SIG_ROW * packed_count;
    const size_t quorum_size = QUORUM_HEAD + KEY_ROW * (size_t)keys + SIG_ROW * packed_count;
    const size_t consume_size = 457 + 6698 * packed_count;
    const size_t fixed_work = sizeof(struct transient) + state_size + packed_size + quorum_size + consume_size;
    if (scratch_size > SIZE_MAX - fixed_work) return 103;
    struct transient *w = calloc(1, fixed_work + scratch_size);
    if (!w) return 103;
    uint8_t *scratch = w->storage;
    uint8_t *state = scratch + scratch_size;
    uint8_t *packed = state + state_size;
    uint8_t *quorum = packed + packed_size;
    uint8_t *consume = quorum + quorum_size;
    uint64_t result = 105;
    uint64_t code = trnm_bundle_v1_unsigned(wire, extent, w->bundle, 168,
                                          scratch, scratch_size);
    if (code) {
        result = code == 100 ? 104 : (code == 102 || code == 103 || code >> 32 ? 105 : 24);
        goto done;
    }
    memcpy(w->identity, a + A_NETWORK, 32);
    w->identity[32] = 1;
    if (trnm_bundle_v1_identity(w->identity, 33, w->digest, 32, scratch, scratch_size)) goto done;
    w->binding[0] = 1;
    memcpy(w->binding + 1, w->digest, 32);
    memcpy(w->binding + 33, wire + 42, 32);
    put64(w->binding + 65, signature_count);
    if (packed_count && (!signatures || !disjoint(output, RESULT_BYTES, signatures,
                                packed_count * sizeof(*signatures)))) { result = 104; goto done; }
    for (size_t i = 0; i < packed_count; ++i)
        put64(w->binding + 73 + i * 8, signatures[i].signature_size);
    result = trnm_bundle_v1_guard(w->binding, sizeof w->binding, w->digest, 0, scratch, scratch_size);
    if (result) goto done;
    result = 105;
    put16(packed, signature_count);
    for (size_t i = 0; i < packed_count; ++i) {
        if (!signatures[i].signature ||
            !disjoint(output, RESULT_BYTES, signatures[i].signature, SIG_BYTES)) { result = 104; goto done; }
        uint8_t *row = packed + 2 + i * SIG_ROW;
        memcpy(row, signatures[i].key_id, 32);
        put16(row + 32, SIG_BYTES);
        memcpy(row + 34, signatures[i].signature, SIG_BYTES);
    }
    code = trnm_bundle_v1_locator(packed, packed_size, w->digest, 32, scratch, scratch_size);
    if (code) { result = 24; goto done; }
    w->binding[0] = 2;
    memcpy(w->binding + 1, w->digest, 32);
    memcpy(w->binding + 33, wire + 74, 32);
    result = trnm_bundle_v1_guard(w->binding, 65, w->digest, 0, scratch, scratch_size);
    if (result) goto done;
    result = 105;
    memcpy(w->root_digest, a + A_ROOT_DIGEST, 32);
    memcpy(w->metadata, m, 176);
    state_projection(state, a, m, observed_at, (size_t)history);
    if (trnm_bundle_v1_message(state, 155, w->message, 184, scratch, scratch_size)) goto done;
    put16(quorum, keys);
    put16(quorum + 2, signature_count);
    memcpy(quorum + 4, role, 2);
    quorum[6] = 1;
    memcpy(quorum + 8, a + A_NETWORK, 32);
    memcpy(quorum + 40, a + A_GENERATION, 8);
    memcpy(quorum + 48, w->message, 184);
    const uint8_t *key = role + 10;
    for (size_t i = 0; i < (size_t)keys; ++i) {
        if (le64(key + 32) != KEY_BYTES) goto done;
        memcpy(quorum + QUORUM_HEAD + i * KEY_ROW, key, 32);
        memcpy(quorum + QUORUM_HEAD + i * KEY_ROW + 32, key + 40, KEY_BYTES);
        key += 40 + KEY_BYTES;
    }
    memcpy(quorum + QUORUM_HEAD + (size_t)keys * KEY_ROW, packed + 2, packed_size - 2);
    /* This is the one actual callback quorum verification. Its result never
     * crosses the ABI; all supplied signatures are verified before state gates. */
    code = trnm_prepared_callback_verify(pointer_at(initial, 40), quorum, quorum_size,
                                         scratch, scratch_size);
    if (code) { result = 24; goto done; }
    code = trnm_bundle_v1_state(state, state_size, w->proposal, 64, scratch, scratch_size);
    result = state_error(code);
    if (result) goto done;
    /* The continuation re-encodes the same live metadata and checks the private
     * observation, without evaluating a second signature equation. */
    state_projection(state, a, m, observed_at, (size_t)history);
    if (trnm_bundle_v1_message(state, 155, w->message_again, 184, scratch, scratch_size)) {
        result = 105; goto done;
    }
    consume_projection(consume, w, a, m, signatures, packed_count, packed);
    result = trnm_bundle_v1_guard(consume, consume_size, w->digest, 0, scratch, scratch_size);
    if (result) goto done;
    if (w->proposal[32] > 1) { result = 105; goto done; }
    memcpy(w->result, w->bundle, 168);
    put64(w->result + 168, 1);
    memcpy(w->result + 176, m + 48, 8);
    memcpy(w->result + 184, m + 136, 32);
    memcpy(w->result + 216, w->proposal, 32);
    publish(a, m, w, observed_at, (size_t)history, output);
done:
    free(w);
    return result;
}
