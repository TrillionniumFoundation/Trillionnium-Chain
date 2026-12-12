#ifndef TRNM_PRIVATE_MANUAL_QUALIFICATION_COMMON_H
#define TRNM_PRIVATE_MANUAL_QUALIFICATION_COMMON_H
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <inttypes.h>
#include <dlfcn.h>
#include "worker_private_manual_append.h"

typedef trnm_worker_private_owner_v1 *(*context_fn)(void);
typedef uint64_t (*native_fn)(trnm_worker_private_owner_v1 *, const unsigned char *, size_t,
                             const unsigned char *, size_t, trnm_worker_private_manual_result_v1 *);
typedef uint64_t (*original_fn)(const unsigned char *, size_t, const unsigned char *, size_t,
                               unsigned char *, size_t);
struct loaded_owner {
    void *library;
    context_fn context;
    native_fn native;
    original_fn original;
};
static int load_owner(const char *path, const char *kind, struct loaded_owner *owner) {
    memset(owner, 0, sizeof(*owner));
    owner->library = dlopen(path, RTLD_NOW | RTLD_LOCAL);
    if (owner->library == NULL) return 0;
    void *symbol;
    if (strcmp(kind, "native") == 0) {
        symbol = dlsym(owner->library, "trnm_worker_private_owner_context_v1");
        if (symbol == NULL) return 0;
        memcpy(&owner->context, &symbol, sizeof(owner->context));
        symbol = dlsym(owner->library, "trnm_worker_private_manual_append_v1");
        if (symbol == NULL) return 0;
        memcpy(&owner->native, &symbol, sizeof(owner->native));
        if (owner->context() != owner->context()) return 0;
    } else if (strcmp(kind, "original") == 0) {
        symbol = dlsym(owner->library, "trnm_original_private_manual_call_v1");
        if (symbol == NULL) return 0;
        memcpy(&owner->original, &symbol, sizeof(owner->original));
    } else return 0;
    return 1;
}
static int render_native_error(uint64_t status, char *output, size_t capacity) {
    const uint64_t tag = status >> 32;
    const uint32_t detail = (uint32_t)status;
    const char *message = NULL;
    if (tag == 0 && detail == 0) message = "";
    else if (tag == 3) {
        const char *const domain[] = {NULL, "manual submission requires one complete JSON line",
            "private manual submission journal required", "manual submission length overflow",
            "manual submission journal capacity", "incomplete manual submission log",
            "manual submission journal replaced during append"};
        if (detail < sizeof(domain) / sizeof(domain[0])) message = domain[detail];
    } else if (tag == 4 && detail == 2) message = "invalid UTF-8 line";
    else if (tag == 1 && detail == 65536) message = "failed to write whole buffer";
    else if (tag == 1 && detail == 65537) message = "failed to fill whole buffer";
    else if (tag == 1 && detail == 65538) message = "file name contained an unexpected NUL byte";
    else if ((tag == 1 || tag == 2) && detail > 0 && detail < 4096) {
        int count = snprintf(output, capacity, "%s (os error %" PRIu32 ")", strerror((int)detail), detail);
        return count >= 0 && (size_t)count < capacity;
    }
    if (message == NULL || strlen(message) >= capacity) return 0;
    memcpy(output, message, strlen(message) + 1);
    return 1;
}
static int invoke_owner(struct loaded_owner *owner, const unsigned char *path, size_t path_bytes,
                        const unsigned char *line, size_t line_bytes, uint64_t *status,
                        trnm_worker_private_manual_result_v1 *result, char *message, size_t capacity) {
    memset(result, 0, sizeof(*result));
    if (owner->native != NULL) {
        *status = owner->native(owner->context(), path, path_bytes, line, line_bytes, result);
        if (result->magic != UINT64_C(0x31304d5052574e54) || result->version != 1 ||
            result->outcome != (*status >> 32) || result->detail != (uint32_t)*status ||
            result->reserved[0] != 0 || result->reserved[1] != 0) return 0;
        return render_native_error(*status, message, capacity);
    }
    unsigned char observation[4096];
    memset(observation, 0xa7, sizeof(observation));
    *status = owner->original(path, path_bytes, line, line_bytes, observation, sizeof(observation));
    uint64_t length;
    memcpy(&length, observation, sizeof(length));
    if (length > sizeof(observation) - 8 || length >= capacity) return 0;
    memcpy(message, observation + 8, (size_t)length);
    message[length] = 0;
    result->magic = UINT64_C(0x31304d5052574e54);
    result->version = 1;
    result->outcome = *status >> 32;
    result->detail = (uint32_t)*status;
    return 1;
}
#endif
