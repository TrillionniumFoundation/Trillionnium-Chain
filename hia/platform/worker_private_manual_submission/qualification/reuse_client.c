#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "caller_common.h"
#include "../worker_private_automatic_submission/qualification/caller_common.h"
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

static int write_owned(const char *path, const char *bytes, mode_t mode) {
    int fd = open(path, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0600);
    if (fd < 0) return 0;
    size_t count = strlen(bytes);
    if (write(fd, bytes, count) != (ssize_t)count || fchmod(fd, mode) != 0) { close(fd); return 0; }
    return close(fd) == 0;
}
static size_t make_typed(unsigned char *raw, uint64_t task, const unsigned char *const fields[4],
                         const size_t lengths[4]) {
    memcpy(raw, "WPMREQ01", 8); auto_put(raw, 8, task);
    size_t at = 48;
    for (size_t i = 0; i < 4; ++i) {
        auto_put(raw, 16 + 8 * i, lengths[i]); memcpy(raw + at, fields[i], lengths[i]); at += lengths[i];
    }
    return at;
}
static int typed_call(struct typed_owner *owner, const char *path, const unsigned char *request,
                       size_t bytes, uint64_t expected, uint64_t clocks) {
    unsigned char saved[8192], guarded[320];
    if (bytes > sizeof(saved)) return 0;
    memcpy(saved, request, bytes); memset(guarded, 0xa7, sizeof(guarded));
    unsigned char *result = guarded + 32;
    uint64_t status; char message[4096];
    trnm_clock_fixture_set(1, 1770000000, 123456789, EIO);
    if (!invoke_typed(owner, (const unsigned char *)path, strlen(path), request, bytes,
        &status, result, message, sizeof(message)) || status != expected || trnm_clock_fixture_calls() != clocks
        || memcmp(saved, request, bytes) != 0) return 0;
    for (size_t i = 0; i < 32; ++i) if (guarded[i] != 0xa7 || guarded[288 + i] != 0xa7) return 0;
    if (owner->native != NULL) {
        if (status == 0 && typed_word(result, 16) != 7) return 0;
        if (typed_word(result, 144) > 3 && typed_word(result, 216) != 1) return 0;
    }
    return printf("T %" PRIu64 " %" PRIu64 " %zu %s\n", status, clocks, strlen(message), message) > 0;
}
static int auto_call(struct automatic_owner *owner, const char *path, const char *salt,
                      uint64_t expected, uint64_t clocks) {
    unsigned char request[182], result[320];
    memcpy(request, "WARPQ001", 8); auto_put(request, 8, 7); auto_put(request, 16, 6);
    auto_put(request, 24, 64); auto_put(request, 32, 64); auto_put(request, 40, 0);
    memcpy(request + 48, "worker", 6);
    for (size_t i = 0; i < 32; ++i) {
        memcpy(request + 54 + i * 2, "ab", 2); memcpy(request + 118 + i * 2, salt, 2);
    }
    uint64_t status; char message[4096];
    trnm_clock_fixture_set(1, 1770000000, 123456789, EIO);
    if (!invoke_automatic(owner, (const unsigned char *)path, strlen(path), request, sizeof(request),
        &status, result, message, sizeof(message)) || status != expected || trnm_clock_fixture_calls() != clocks) return 0;
    for (size_t i = 0; i < 32; ++i) {
        if (status == 0 && memcmp(result + 128 + i * 2, "12", 2) != 0) return 0;
    }
    return printf("A %" PRIu64 " %" PRIu64 " %zu %s\n", status, clocks, strlen(message), message) > 0;
}
static int raw_call(struct typed_owner *owner, const char *path, const char *line, uint64_t expected) {
    trnm_worker_private_manual_result_v1 result;
    uint64_t status; char message[4096];
    trnm_clock_fixture_set(1, 1770000000, 123456789, EIO);
    if (!invoke_owner(&owner->raw, (const unsigned char *)path, strlen(path), (const unsigned char *)line, strlen(line),
        &status, &result, message, sizeof(message)) || status != expected || trnm_clock_fixture_calls() != 0) return 0;
    return printf("M %" PRIu64 " %zu %s\n", status, strlen(message), message) > 0;
}
#define TYPED(path, status) do { if (!typed_call(&typed, path, request, bytes, status, 1)) return __LINE__; } while (0)
#define AUTO(path, salt, status, clocks) do { if (!auto_call(&automatic, path, salt, status, clocks)) return __LINE__; } while (0)
#define RAW(path, line, status) do { if (!raw_call(&typed, path, line, status)) return __LINE__; } while (0)

int main(int argc, char **argv) {
    if (argc != 4 || chdir(argv[3]) != 0) return 1;
    struct typed_owner typed; struct automatic_owner automatic;
    if (!load_typed_owner(argv[1], argv[2], &typed) || !load_automatic(argv[1], argv[2], &automatic)) return 2;
    if (typed.native != NULL && typed.raw.context() != automatic.manual.context()) return 3;
    unsigned char request[8192], worker[4097];
    if (!typed_call(&typed, "./not-created", (const unsigned char *)"bad", 3, (UINT64_C(4) << 32) | 2, 0)) return 4;
    if (access("./not-created", F_OK) == 0 || errno != ENOENT) return 5;
    const unsigned char *fields[4] = {(const unsigned char *)"", (const unsigned char *)"",
        (const unsigned char *)"", (const unsigned char *)""};
    size_t lengths[4] = {0, 0, 0, 0};
    size_t bytes = make_typed(request, UINT64_MAX, fields, lengths); TYPED("./empty", 0);
    fields[0] = (const unsigned char *)"\0\r\n"; fields[1] = (const unsigned char *)"'\\\"";
    fields[2] = (const unsigned char *)"\x01\x1f\t"; fields[3] = (const unsigned char *)"\xe4\xb8\xad\xf0\x9f\x99\x82";
    lengths[0] = lengths[1] = lengths[2] = 3; lengths[3] = 7;
    bytes = make_typed(request, 9, fields, lengths); TYPED("./controls", 0);
    memset(worker, 'w', sizeof(worker)); fields[0] = worker; lengths[0] = sizeof(worker);
    bytes = make_typed(request, 9, fields, lengths); TYPED("./long-worker", 0);
    fields[0] = (const unsigned char *)"ordinary"; lengths[0] = 8;
    bytes = make_typed(request, 9, fields, lengths);
    RAW("./opaque", "not-json", 0);
    TYPED("./opaque", 0);
    AUTO("./opaque", "12", (UINT64_C(3) << 32) | 9, 0);
    TYPED("./opaque", 0);
    AUTO("./good", "12", 0, 1);
    TYPED("./good", 0);
    AUTO("./good", "34", 0, 0);
    RAW("./good", "not-json", 0);
    AUTO("./good", "34", (UINT64_C(3) << 32) | 9, 0);
    TYPED("./good", 0);
    if (!write_owned("./privacy", "", 0640)) return 6;
    TYPED("./privacy", (UINT64_C(3) << 32) | 2);
    if (chmod("./privacy", 0600) != 0) return 7;
    TYPED("./privacy", 0);
    if (!write_owned("./incomplete", "old", 0600)) return 8;
    TYPED("./incomplete", (UINT64_C(3) << 32) | 5);
    if (!write_owned("./incomplete", "", 0600)) return 9;
    TYPED("./incomplete", 0);
    if (symlink("good", "./link") != 0) return 10;
    TYPED("./link", (UINT64_C(2) << 32) | ELOOP);
    if (unlink("./link") != 0) return 11;
    TYPED("./link", 0);
    TYPED("bare", (UINT64_C(1) << 32) | ENOENT);
    TYPED("bare", (UINT64_C(1) << 32) | ENOENT);
    RAW("./bare", "not-json", 0);
    TYPED("./bare", 0);
    if (fflush(stdout) != 0 || dlclose(automatic.manual.library) != 0 || dlclose(typed.raw.library) != 0) return 12;
    return 0;
}
