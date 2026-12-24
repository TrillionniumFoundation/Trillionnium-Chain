#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "caller_common.h"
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
static size_t make_request(unsigned char *raw, const char *worker, const char *salt) {
    size_t length = strlen(worker);
    memcpy(raw, "WARPQ001", 8); auto_put(raw, 8, 7); auto_put(raw, 16, length);
    auto_put(raw, 24, 64); auto_put(raw, 32, 64); auto_put(raw, 40, 0);
    memcpy(raw + 48, worker, length);
    for (size_t i = 0; i < 32; ++i) { memcpy(raw + 48 + length + i * 2, "ab", 2); memcpy(raw + 112 + length + i * 2, salt, 2); }
    return 176 + length;
}
static int auto_call(struct automatic_owner *owner, const char *path, const char *worker, const char *proposed,
                     uint64_t expected, const char *selected, uint64_t clocks) {
    unsigned char request[256], result[320], expected_salt[64];
    size_t length = make_request(request, worker, proposed);
    uint64_t status; char message[4096];
    trnm_clock_fixture_set(1, 1700000000, 123456789, EIO);
    if (!invoke_automatic(owner, (const unsigned char *)path, strlen(path), request, length,
        &status, result, message, sizeof(message)) || status != expected || trnm_clock_fixture_calls() != clocks) return 0;
    memset(expected_salt, 0, sizeof(expected_salt));
    if (selected != NULL) for (size_t i = 0; i < 32; ++i) memcpy(expected_salt + i * 2, selected, 2);
    if (memcmp(result + 128, expected_salt, 64) != 0) return 0;
    if (owner->native != NULL && auto_word(result, 16) > 3 && auto_word(result, 96) != 1) return 0;
    if (printf("A %" PRIu64 " %" PRIu64 " ", status, clocks) < 0) return 0;
    for (size_t i = 128; i < 192; ++i) if (printf("%02x", result[i]) < 0) return 0;
    return printf(" %zu %s\n", strlen(message), message) > 0;
}
static int manual_call(struct automatic_owner *owner, const char *path, const char *line, size_t bytes, uint64_t expected) {
    trnm_worker_private_manual_result_v1 result;
    uint64_t status; char message[4096];
    trnm_clock_fixture_set(1, 1700000000, 123456789, EIO);
    if (!invoke_owner(&owner->manual, (const unsigned char *)path, strlen(path), (const unsigned char *)line, bytes,
        &status, &result, message, sizeof(message)) || status != expected || trnm_clock_fixture_calls() != 0) return 0;
    if (owner->manual.native != NULL && result.stage > 3 && result.local_mutex_released != 1) return 0;
    return printf("M %" PRIu64 " %zu %s\n", status, strlen(message), message) > 0;
}
#define AUTO(path,worker,salt,status,selected,clocks) do { if (!auto_call(&owner,path,worker,salt,status,selected,clocks)) return __LINE__; } while(0)
#define MANUAL(path,line,status) do { if (!manual_call(&owner,path,line,strlen(line),status)) return __LINE__; } while(0)
int main(int argc, char **argv) {
    if (argc != 4 || chdir(argv[3]) != 0) return 1;
    struct automatic_owner owner;
    if (!load_automatic(argv[1], argv[2], &owner)) return 2;
    AUTO("./not-created", "", "12", (UINT64_C(3) << 32) | 1, NULL, 0);
    MANUAL("./not-created", "bad\r", (UINT64_C(3) << 32) | 1);
    AUTO("./good", "worker", "12", 0, "12", 1);
    AUTO("./good", "worker", "34", 0, "12", 0);
    char record[16384]; int descriptor = open("./good", O_RDONLY | O_CLOEXEC);
    if (descriptor < 0) return 3;
    ssize_t length = read(descriptor, record, sizeof(record));
    if (length < 1 || length == (ssize_t)sizeof(record) || record[length - 1] != '\n' || close(descriptor) != 0) return 4;
    if (!manual_call(&owner, "./good", record, (size_t)length - 1, 0)) return 5;
    AUTO("./good", "worker", "34", 0, "12", 0);
    AUTO("./good", "wrong", "12", (UINT64_C(3) << 32) | 10, NULL, 0);
    MANUAL("./opaque", "not-json", 0);
    AUTO("./opaque", "worker", "12", (UINT64_C(3) << 32) | 9, NULL, 0);
    if (!write_owned("./opaque", "", 0600)) return 6;
    AUTO("./opaque", "worker", "12", 0, "12", 1);
    if (!write_owned("./privacy", "", 0640)) return 7;
    AUTO("./privacy", "worker", "12", (UINT64_C(3) << 32) | 4, NULL, 0);
    if (chmod("./privacy", 0600) != 0) return 8;
    AUTO("./privacy", "worker", "12", 0, "12", 1);
    if (!write_owned("./incomplete", "old", 0600)) return 9;
    AUTO("./incomplete", "worker", "12", (UINT64_C(3) << 32) | 6, NULL, 0);
    if (!write_owned("./incomplete", "", 0600)) return 10;
    AUTO("./incomplete", "worker", "12", 0, "12", 1);
    if (symlink("good", "./link") != 0) return 11;
    AUTO("./link", "worker", "12", (UINT64_C(2) << 32) | ELOOP, NULL, 0);
    if (unlink("./link") != 0) return 12;
    AUTO("./link", "worker", "12", 0, "12", 1);
    AUTO("bare", "worker", "12", (UINT64_C(1) << 32) | ENOENT, NULL, 1);
    AUTO("bare", "worker", "34", 0, "12", 0);
    if (fflush(stdout) != 0 || dlclose(owner.manual.library) != 0) return 13;
    return 0;
}
