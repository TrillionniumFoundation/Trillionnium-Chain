#ifndef TRNM_PRIVATE_AUTOMATIC_QUALIFICATION_COMMON_H
#define TRNM_PRIVATE_AUTOMATIC_QUALIFICATION_COMMON_H
#include "worker_private_automatic_submission.h"
#include "../worker_private_manual_append/qualification/caller_common.h"

#ifdef __cplusplus
extern "C" {
#endif
void trnm_clock_fixture_set(uint64_t, int64_t, int64_t, int);
uint64_t trnm_clock_fixture_calls(void);
#ifdef __cplusplus
}
#endif

typedef uint64_t (*automatic_native_fn)(const void *, const unsigned char *, uint64_t,
                                       const unsigned char *, uint64_t, unsigned char *);
typedef uint64_t (*automatic_original_fn)(const unsigned char *, size_t, const unsigned char *,
                                         size_t, unsigned char *, size_t);
struct automatic_owner {
    struct loaded_owner manual;
    automatic_native_fn native;
    automatic_original_fn original;
};
static int load_automatic(const char *path, const char *kind, struct automatic_owner *owner) {
    /* The same frozen manual transport is exercised by the mixed clients. */
    (void)&invoke_owner;
    memset(owner, 0, sizeof(*owner));
    if (!load_owner(path, kind, &owner->manual)) return 0;
    void *symbol = dlsym(owner->manual.library, strcmp(kind, "native") == 0
        ? "trnm_worker_private_automatic_submission_v1" : "trnm_original_private_automatic_call_v1");
    if (symbol == NULL) return 0;
    if (strcmp(kind, "native") == 0) memcpy(&owner->native, &symbol, sizeof(owner->native));
    else memcpy(&owner->original, &symbol, sizeof(owner->original));
    return 1;
}
static uint64_t auto_word(const unsigned char *raw, size_t offset) {
    uint64_t value; memcpy(&value, raw + offset, sizeof(value)); return value;
}
static void auto_put(unsigned char *raw, size_t offset, uint64_t value) {
    memcpy(raw + offset, &value, sizeof(value));
}
static int automatic_error(uint64_t status, const unsigned char *result, char *output, size_t capacity) {
    uint64_t tag = status >> 32; uint32_t detail = (uint32_t)status;
    const char *message = NULL;
    if (status == 0) message = "";
    else if (tag == 3) {
        const char *const messages[] = {NULL, "invalid worker identity", "invalid result digest",
            "invalid proposed salt", "private automatic submission journal required", "submission log capacity",
            "incomplete submission log; refuse replay", NULL, "empty submission log row",
            "invalid submission log row", "conflicting task submission identity", "tampered retained commitment",
            "conflicting duplicate submission records", "retained submission journal replaced during replay",
            "submission journal replaced during commit"};
        if (detail < sizeof(messages) / sizeof(messages[0])) message = messages[detail];
        if (detail == 7) {
            uint64_t at = auto_word(result, 256), length = auto_word(result, 264);
            int count = length ? snprintf(output, capacity, "invalid utf-8 sequence of %" PRIu64
                " bytes from index %" PRIu64, length, at) : snprintf(output, capacity,
                "incomplete utf-8 byte sequence from index %" PRIu64, at);
            return count >= 0 && (size_t)count < capacity;
        }
    } else if (tag == 4 && detail == 2) message = "invalid automatic argument frame";
    else if (tag == 1 && detail == 65536) message = "failed to write whole buffer";
    else if (tag == 1 && detail == 65537) message = "failed to fill whole buffer";
    else if (tag == 1 && detail == 65538) message = "file name contained an unexpected NUL byte";
    else if ((tag == 1 || tag == 2 || tag == 6) && detail > 0 && detail < 4096) {
        int count = snprintf(output, capacity, "%s (os error %" PRIu32 ")", strerror((int)detail), detail);
        return count >= 0 && (size_t)count < capacity;
    }
    if (message == NULL || strlen(message) >= capacity) return 0;
    memcpy(output, message, strlen(message) + 1); return 1;
}
static int invoke_automatic(struct automatic_owner *owner, const unsigned char *path, size_t path_bytes,
                            const unsigned char *request, size_t request_bytes, uint64_t *status,
                            unsigned char result[320], char *message, size_t capacity) {
    memset(result, 0, 320);
    if (owner->native != NULL) {
        *status = owner->native(owner->manual.context(), path, path_bytes, request, request_bytes, result);
        if (auto_word(result, 0) != UINT64_C(0x31304f5455415057) || auto_word(result, 8) != 1 ||
            auto_word(result, 24) != (*status >> 32) || auto_word(result, 32) != (uint32_t)*status) return 0;
        for (size_t at = 280; at < 320; ++at) if (result[at]) return 0;
        if (*status) for (size_t at = 128; at < 192; ++at) if (result[at]) return 0;
        return automatic_error(*status, result, message, capacity);
    }
    unsigned char observation[4096]; memset(observation, 0xa7, sizeof(observation));
    *status = owner->original(path, path_bytes, request, request_bytes, observation, sizeof(observation));
    uint64_t length = auto_word(observation, 0);
    if (length > sizeof(observation) - 88 || length >= capacity) return 0;
    memcpy(message, observation + 88, (size_t)length); message[length] = 0;
    auto_put(result, 0, UINT64_C(0x31304f5455415057)); auto_put(result, 8, 1);
    auto_put(result, 24, *status >> 32); auto_put(result, 32, (uint32_t)*status);
    memcpy(result + 128, observation + 24, 64);
    memcpy(result + 256, observation + 8, 16);
    return 1;
}
#endif
