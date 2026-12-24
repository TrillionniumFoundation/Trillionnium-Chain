#ifndef TRNM_TYPED_MANUAL_QUALIFICATION_COMMON_H
#define TRNM_TYPED_MANUAL_QUALIFICATION_COMMON_H
#include "worker_private_manual_submission.h"
#include "../worker_private_manual_append/qualification/caller_common.h"

#ifdef __cplusplus
extern "C" {
#endif
void trnm_clock_fixture_set(uint64_t, int64_t, int64_t, int);
uint64_t trnm_clock_fixture_calls(void);
#ifdef __cplusplus
}
#endif

typedef uint64_t (*typed_native_fn)(trnm_worker_private_owner_v1 *, const unsigned char *, uint64_t,
                                   const unsigned char *, uint64_t, unsigned char *);
typedef uint64_t (*typed_original_fn)(const unsigned char *, size_t, const unsigned char *, size_t,
                                     unsigned char *, size_t);
struct typed_owner { struct loaded_owner raw; typed_native_fn native; typed_original_fn original; };
static uint64_t typed_word(const unsigned char *data, size_t at) {
    uint64_t value; memcpy(&value, data + at, sizeof(value)); return value;
}
static int load_typed_owner(const char *library, const char *kind, struct typed_owner *owner) {
    (void)&invoke_owner;
    memset(owner, 0, sizeof(*owner));
    if (!load_owner(library, kind, &owner->raw)) return 0;
    void *symbol = dlsym(owner->raw.library, strcmp(kind, "native") == 0
        ? "trnm_worker_private_manual_submission_v1" : "trnm_original_private_manual_submission_call_v1");
    if (symbol == NULL) return 0;
    if (strcmp(kind, "native") == 0) memcpy(&owner->native, &symbol, sizeof(owner->native));
    else memcpy(&owner->original, &symbol, sizeof(owner->original));
    return 1;
}
static int invoke_typed(struct typed_owner *owner, const unsigned char *path, size_t path_bytes,
                        const unsigned char *request, size_t request_bytes, uint64_t *status,
                        unsigned char result[256], char *message, size_t capacity) {
    memset(result, 0, 256);
    if (owner->native != NULL) {
        *status = owner->native(owner->raw.context(), path, path_bytes, request, request_bytes, result);
        if (typed_word(result, 0) != UINT64_C(0x31304255534d5057) || typed_word(result, 8) != 1 ||
            typed_word(result, 24) != *status) return 0;
        if (*status == ((UINT64_C(4) << 32) | 2)) {
            const char text[] = "invalid typed manual argument frame";
            if (capacity < sizeof(text)) return 0;
            memcpy(message, text, sizeof(text)); return 1;
        }
        if ((*status >> 32) == 6 && (uint32_t)*status > 0 && (uint32_t)*status < 4096) {
            int count = snprintf(message, capacity, "%s (os error %" PRIu32 ")",
                                 strerror((int)(uint32_t)*status), (uint32_t)*status);
            return count >= 0 && (size_t)count < capacity;
        }
        return render_native_error(*status, message, capacity);
    }
    unsigned char output[4096]; memset(output, 0xa7, sizeof(output));
    *status = owner->original(path, path_bytes, request, request_bytes, output, sizeof(output));
    uint64_t length = typed_word(output, 0);
    if (length > sizeof(output) - 8 || length >= capacity) return 0;
    memcpy(message, output + 8, (size_t)length); message[length] = 0;
    uint64_t value = UINT64_C(0x31304255534d5057); memcpy(result, &value, sizeof(value));
    value = 1; memcpy(result + 8, &value, sizeof(value));
    memcpy(result + 24, status, sizeof(*status)); return 1;
}
#endif
