/* Private qualification carrier. HIA owns framing, replay, SQL and publication.
 * These functions transport exact private loans to the three linked HIA images
 * and the already checked native SQLite provider. No column/event parser,
 * projected business state, supplied digest, or acceptance callback exists. */
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define PRIVATE __attribute__((visibility("hidden")))
typedef uint64_t step(const unsigned char *, uint64_t, unsigned char *, uint64_t,
                      unsigned char *, uint64_t);
extern PRIVATE step trnm_generation_owner_step;
extern PRIVATE step trnm_generation_owner_snapshot;
extern PRIVATE step trnm_generation_owner_append;
extern PRIVATE void *trnm_task_provider_new(void);
extern PRIVATE uint64_t trnm_task_provider(void *, uint64_t, const void *, uint64_t,
                                         void *, uint64_t);
extern PRIVATE uint64_t trnm_task_provider_reset(void *);
extern PRIVATE void trnm_task_provider_free(void *);

#ifdef TRNM_GENERATION_OWNER_OBSERVER
extern PRIVATE void trnm_generation_owner_observe(uint64_t, uint64_t, uint64_t,
                                                uint64_t, const unsigned char *);
#endif

enum {
    OWNER = 65536, SNAPSHOT = 1048576, WORK = 1328, INPUT = 17040,
    REQUEST = 17116, RESPONSE = 16408, OUTPUT = 40, PENDING = 198,
    MECHANICAL_REFUSAL = 107,
};
struct private_buffers {
    unsigned char owner[OWNER], work[WORK];
    unsigned char returned[SNAPSHOT], leaf_work[WORK];
    unsigned char leaf_input[REQUEST], response[RESPONSE], input[INPUT];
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
    if (op == 2 || op == 3 || op == 5 || op == 7 || op == 9 || op == 15) return 1;
    return action == 1 ? op == 8 : op == 6 || op == 10;
}

static int leaf(struct private_buffers *b, void *provider, uint64_t action, uint64_t n) {
    const size_t capacity = action == 1 ? SNAPSHOT : OWNER;
    step *run = action == 1 ? trnm_generation_owner_snapshot : trnm_generation_owner_append;
    unsigned char *state = b->returned;
    const unsigned char *raw = b->leaf_input;
    memcpy(b->leaf_input, b->owner + 32768, (size_t)n);
    memset(b->returned, 0, sizeof(b->returned));
    memset(b->leaf_work, 0, sizeof(b->leaf_work));
    for (size_t calls = 0; calls < 4U * 49152U + 128U; calls++) {
        const uint64_t native_result = run(raw, n, state, capacity, b->leaf_work, WORK);
        if (native_result >> 32) return 0;
        const uint32_t code = (uint32_t)native_result;
        if (code != PENDING) {
            store_word(b->returned + 248, code);
            return 1;
        }
        const uint64_t phase = word(state), op = word(state + 8), width = word(state + 16);
        if (word(state + 24) || !opcode(action, op) || width < 8 || width > RESPONSE ||
            width > capacity - 256) return 0;
        n = trnm_task_provider(provider, op, state + 256, width, b->response, RESPONSE);
        if (n < 24 || n > RESPONSE) return 0;
#ifdef TRNM_GENERATION_OWNER_OBSERVER
        trnm_generation_owner_observe(action, phase, op, n, b->response);
#else
        (void)phase;
#endif
        raw = b->response;
    }
    return 0;
}

static uint64_t run(struct private_buffers *b, void *provider, uint64_t length) {
    const unsigned char *raw = b->input;
    for (unsigned call = 0; call < 4; call++) {
        const uint64_t native_result = trnm_generation_owner_step(raw, length, b->owner, OWNER, b->work, WORK);
        if (native_result >> 32) return MECHANICAL_REFUSAL;
        const uint32_t code = (uint32_t)native_result;
        if (code != PENDING) {
            if (code == 0 && (word(b->owner) != 3 || word(b->owner + 24) != OUTPUT))
                return MECHANICAL_REFUSAL;
            if (code != 0 && word(b->owner + 24)) return MECHANICAL_REFUSAL;
            return code;
        }
        const uint64_t action = word(b->owner + 8), size = word(b->owner + 16);
        if (word(b->owner + 24) || (action != 1 && action != 2) || !size || size > REQUEST)
            return MECHANICAL_REFUSAL;
        if (!leaf(b, provider, action, size)) return MECHANICAL_REFUSAL;
        raw = b->returned;
        length = action == 1 ? SNAPSHOT : OWNER;
    }
    return MECHANICAL_REFUSAL;
}

__attribute__((visibility("default")))
uint64_t trnm_generation_sqlite_owner_v2(const unsigned char *input, uint64_t length,
                                       unsigned char *output, uint64_t capacity) {
    if (!input || !length || length > INPUT) return 100;
    if (!output || capacity < OUTPUT) return 102;
    if (!disjoint(input, (size_t)length, output, OUTPUT)) return 100;
    struct private_buffers *buffers = calloc(1, sizeof(*buffers));
    if (!buffers) return 104;
    memcpy(buffers->input, input, (size_t)length);
    void *provider = trnm_task_provider_new();
    uint64_t result = 104;
    if (provider) {
        result = run(buffers, provider, length);
        const uint64_t released = trnm_task_provider_reset(provider);
        if (result == 0 && released != 0) result = MECHANICAL_REFUSAL;
        trnm_task_provider_free(provider);
    }
    if (result == 0) memcpy(output, buffers->owner + 60000, OUTPUT);
    volatile unsigned char *erase = (volatile unsigned char *)buffers;
    for (size_t i = 0; i < sizeof(*buffers); i++) erase[i] = 0;
    free(buffers);
    return result;
}
