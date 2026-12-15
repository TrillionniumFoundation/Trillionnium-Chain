/* Exact private buffer transport. Native HIA owns all journal, replay, SQL,
 * handle-transfer and publication decisions. No request/reply fields other
 * than mechanical continuations and actual numeric return codes are edited. */
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define PRIVATE __attribute__((visibility("hidden")))
typedef uint64_t step(const unsigned char *, uint64_t, unsigned char *, uint64_t,
                      unsigned char *, uint64_t);
extern PRIVATE step trnm_generation_owner_v5_stage;
extern PRIVATE step trnm_generation_owner_v5_initialize;
extern PRIVATE step trnm_generation_owner_v5_step;
extern PRIVATE step trnm_generation_owner_v5_snapshot;
extern PRIVATE step trnm_generation_owner_v5_append;
extern PRIVATE void *trnm_task_provider_new(void);
extern PRIVATE uint64_t trnm_task_provider(void *, uint64_t, const void *, uint64_t,
                                         void *, uint64_t);
extern PRIVATE uint64_t trnm_task_provider_reset(void *);
extern PRIVATE void trnm_task_provider_free(void *);

#ifdef TRNM_GENERATION_OWNER_OBSERVER
extern PRIVATE void trnm_generation_owner_v3_observe(uint64_t, uint64_t, uint64_t,
                                                   uint64_t, const unsigned char *);
#endif

enum {
    OWNER = 65536, SNAPSHOT = 1048576, WORK = 1328, INPUT = 17040,
    REQUEST = 17116, RESPONSE = 16408, OUTPUT = 40, PENDING = 198,
    INITIAL = 8192, SOURCE = 17008, PUBLISHED = 72,
    MECHANICAL_REFUSAL = 107, COMMIT_UNCERTAINTY = 106,
};
struct private_buffers {
    unsigned char owner[OWNER], work[SNAPSHOT];
    unsigned char snapshot[SNAPSHOT], append[OWNER], leaf_work[WORK];
    unsigned char leaf_input[REQUEST], response[RESPONSE], input[INPUT];
    unsigned char stage[OWNER], stage_work[WORK], source[SOURCE];
    unsigned char initializer[INITIAL], initializer_work[INITIAL];
};

static uint64_t word(const unsigned char *bytes) {
    uint64_t value = 0;
    for (size_t i = 0; i < 8; i++) value |= (uint64_t)bytes[i] << (8 * i);
    return value;
}

static void store_word(unsigned char *bytes, uint64_t value) {
    for (size_t i = 0; i < 8; i++) bytes[i] = (unsigned char)(value >> (8 * i));
}

static int disjoint(const void *a, size_t n, const void *b, size_t m) {
    const uintptr_t x = (uintptr_t)a, y = (uintptr_t)b;
    return x <= UINTPTR_MAX - n && y <= UINTPTR_MAX - m &&
           (x + n <= y || y + m <= x);
}

static int opcode(uint64_t action, uint64_t op) {
    if (op == 5 || op == 7 || op == 9) return 1;
    if (action == 1) return op == 8;
    if (action == 2) return op == 6 || op == 10;
    if (action == 3) return op == 8;
    if (action == 5) return op == 8 || op == 3;
    return 0;
}

static int leaf(struct private_buffers *b, void *provider, uint64_t action, uint64_t n) {
    const int scan = action == 1 || action == 3 || action == 5;
    const size_t capacity = scan ? SNAPSHOT : OWNER;
    step *run = scan ? trnm_generation_owner_v5_snapshot : trnm_generation_owner_v5_append;
    unsigned char *state = scan ? b->snapshot : b->append;
    const unsigned char *raw = b->leaf_input;
    if (action == 1) {
        if (n < 33 || n > 544 || n > REQUEST - INITIAL) return 0;
        memcpy(b->leaf_input, b->initializer, INITIAL);
        memcpy(b->leaf_input + INITIAL, b->owner + 32768, (size_t)n);
        n += INITIAL;
    } else {
        memcpy(b->leaf_input, b->owner + 32768, (size_t)n);
    }
    if (action == 1 || action == 2) memset(state, 0, capacity);
    memset(b->leaf_work, 0, sizeof(b->leaf_work));
    for (size_t calls = 0; calls < 4U * 49152U + 128U; calls++) {
        const uint64_t native_result = run(raw, n, state, capacity, b->leaf_work, WORK);
        if (native_result >> 32) return 0;
        const uint32_t code = (uint32_t)native_result;
        if (code != PENDING) {
            store_word(state + 248, code);
            return 1;
        }
        const uint64_t phase = word(state), op = word(state + 8), width = word(state + 16);
        if (word(state + 24) || !opcode(action, op) || width < 8 || width > RESPONSE ||
            width > capacity - 256) return 0;
        n = trnm_task_provider(provider, op, state + 256, width, b->response, RESPONSE);
        if (n < 24 || n > RESPONSE) return 0;
#ifdef TRNM_GENERATION_OWNER_OBSERVER
        trnm_generation_owner_v3_observe(action, phase, op, n, b->response);
#else
        (void)phase;
#endif
        raw = b->response;
    }
    return 0;
}

static uint64_t run_owner(struct private_buffers *b, void *provider, uint64_t length) {
    const unsigned char *raw = b->input;
    for (unsigned call = 0; call < 7; call++) {
        const uint64_t native_result = trnm_generation_owner_v5_step(
            raw, length, b->owner, OWNER, b->work, SNAPSHOT);
        const uint64_t refusal = word(b->owner) >= 4 ? COMMIT_UNCERTAINTY : MECHANICAL_REFUSAL;
        if (native_result >> 32) return refusal;
        const uint32_t code = (uint32_t)native_result;
        if (code != PENDING) {
            if (code == 0 && (word(b->owner) != 6 || word(b->owner + 24) != OUTPUT)) return refusal;
            if (code != 0 && word(b->owner + 24)) return refusal;
            return code;
        }
        const uint64_t action = word(b->owner + 8), size = word(b->owner + 16);
        if (word(b->owner + 24) || action < 1 || action > 5 || !size || size > REQUEST) return refusal;
        if (!leaf(b, provider, action, size))
            return action >= 4 ? COMMIT_UNCERTAINTY : MECHANICAL_REFUSAL;
        const int scan = action == 1 || action == 3 || action == 5;
        raw = scan ? b->snapshot : b->append;
        length = scan ? SNAPSHOT : OWNER;
    }
    return word(b->owner) >= 4 ? COMMIT_UNCERTAINTY : MECHANICAL_REFUSAL;
}

/* Both continuations use this exact provider. The initializer's private
 * retained state reaches only the first snapshot request; no C acceptance
 * bit, journal identity or database handle is manufactured. */
static uint64_t stage_refusal(const struct private_buffers *b) {
    return word(b->initializer + 3072) || word(b->stage) >= 2
        ? COMMIT_UNCERTAINTY : MECHANICAL_REFUSAL;
}

static int initialize(struct private_buffers *b, void *provider, uint64_t n) {
    const unsigned char *raw = b->stage + 32768;
    if (n < 101 || n > 612) return 0;
    for (unsigned calls = 0; calls < 100; calls++) {
        const uint64_t native_result = trnm_generation_owner_v5_initialize(
            raw, n, b->initializer, INITIAL, b->initializer_work, INITIAL);
        if (native_result >> 32) return 0;
        const uint32_t code = (uint32_t)native_result;
        if (code != PENDING) {
            store_word(b->initializer + 248, code);
            return 1;
        }
        const uint64_t phase = word(b->initializer);
        const uint64_t op = word(b->initializer + 8), width = word(b->initializer + 16);
        if (word(b->initializer + 24) || width < 8 || width > 1544 ||
            !(op == 2 || op == 4 || op == 5 || op == 6 || op == 7 ||
              op == 8 || op == 9 || op == 10 || op == 15)) return 0;
        n = trnm_task_provider(provider, op, b->initializer + 256, width,
                               b->response, RESPONSE);
        if (n < 24 || n > 124) return 0;
#ifdef TRNM_GENERATION_OWNER_OBSERVER
        trnm_generation_owner_v3_observe(6, phase, op, n, b->response);
#else
        (void)phase;
#endif
        raw = b->response;
    }
    return 0;
}

static uint64_t run(struct private_buffers *b, void *provider, uint64_t length) {
    const unsigned char *raw = b->source;
    for (unsigned calls = 0; calls < 3; calls++) {
        const uint64_t native_result = trnm_generation_owner_v5_stage(
            raw, length, b->stage, OWNER, b->stage_work, WORK);
        if (native_result >> 32) return stage_refusal(b);
        const uint32_t code = (uint32_t)native_result;
        if (code != PENDING) {
            if (code == 0 && (word(b->stage) != 3 ||
                             word(b->stage + 24) != PUBLISHED)) return stage_refusal(b);
            if (code != 0 && word(b->stage + 24)) return stage_refusal(b);
            return code;
        }
        const uint64_t action = word(b->stage + 8), width = word(b->stage + 16);
        if (word(b->stage + 24) || !width || width > INPUT) return stage_refusal(b);
        if (action == 6 && word(b->stage) == 1) {
            if (!initialize(b, provider, width)) return stage_refusal(b);
            raw = b->initializer;
            length = INITIAL;
        } else if (action == 7 && word(b->stage) == 2) {
            memcpy(b->input, b->stage + 32768, (size_t)width);
            const uint64_t owner_result = run_owner(b, provider, width);
            store_word(b->owner + 248, owner_result);
            raw = b->owner;
            length = OWNER;
        } else {
            return stage_refusal(b);
        }
    }
    return stage_refusal(b);
}

__attribute__((visibility("default")))
uint64_t trnm_generation_sqlite_owner_v5(const unsigned char *input, uint64_t length,
                                       unsigned char *output, uint64_t capacity) {
    if (!input || !length || length > SOURCE) return 100;
    if (!output || capacity < PUBLISHED) return 102;
    if (!disjoint(input, (size_t)length, output, PUBLISHED)) return 100;
    struct private_buffers *buffers = calloc(1, sizeof(*buffers));
    if (!buffers) return 104;
    memcpy(buffers->source, input, (size_t)length);
    void *provider = trnm_task_provider_new();
    uint64_t result = 104;
    if (provider) {
        result = run(buffers, provider, length);
        const uint64_t released = trnm_task_provider_reset(provider);
        if (result == 0 && released != 0) result = COMMIT_UNCERTAINTY;
        trnm_task_provider_free(provider);
    }
    if (result == 0) memcpy(output, buffers->stage + 60000, PUBLISHED);
    volatile unsigned char *erase = (volatile unsigned char *)buffers;
    for (size_t i = 0; i < sizeof(*buffers); i++) erase[i] = 0;
    free(buffers);
    return result;
}
