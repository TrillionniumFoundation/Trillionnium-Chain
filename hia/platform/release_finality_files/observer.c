/* Explicit qualification-only I/O observations and fault fixtures. This unit
 * is absent from ordinary builds. Mutations target disposable test files only;
 * injected EINTR/late-close EIO are not claimed as real kernel-generated errors. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#define PRIVATE __attribute__((visibility("hidden")))
static const char *mode;
static char path[4096];
static unsigned opens, reads, stats, closes, eof, leaf_calls, live, interrupts;
static unsigned local_stats, changed, actual_closes;
static uint64_t bytes, local_bytes, expected, leaf_size, leaf_status;
static int known[3];

static int is(const char *name) { return mode && strcmp(mode, name) == 0; }
static void consumed(int fd) {
    if (close(fd) == 0) {
        if (live) live--;
        actual_closes++;
    }
}
PRIVATE void trnm_file_begin(void) {
    mode = getenv("TRNM_FINALITY_FILE_FAULT");
    opens = reads = stats = closes = eof = leaf_calls = live = interrupts = 0;
    local_stats = changed = actual_closes = 0;
    bytes = local_bytes = expected = leaf_size = leaf_status = 0;
    memset(path, 0, sizeof(path));
    for (unsigned i = 0; i < 3; i++) known[i] = -1;
}
PRIVATE int trnm_file_owner_extent(void) { return is("owner-abi"); }
PRIVATE int trnm_file_openat(int directory, const char *name, int flags, unsigned permissions) {
    const int fd = openat(directory, name, flags, permissions);
    if (fd >= 0) {
        if (opens < 3) known[opens] = fd;
        opens++;
        live++;
        local_stats = 0;
        local_bytes = expected = 0;
        const size_t length = strlen(name);
        if (length < sizeof(path)) memcpy(path, name, length + 1);
    }
    return fd;
}
PRIVATE int trnm_file_fstat(int fd, struct stat *out) {
    stats++;
    local_stats++;
    if (!changed && ((is("stat-ebadf") && local_stats == 1) ||
                     (is("post-stat-ebadf") && local_stats == 2))) {
        consumed(fd);
        changed = 1;
    }
    if (!changed && is("mtime") && local_stats == 2) {
        struct stat prior;
        if (fstat(fd, &prior) == 0) {
            struct timespec times[2] = {prior.st_atim, prior.st_mtim};
            times[1].tv_sec += 1;
            if (futimens(fd, times) != 0) abort();
            changed = 1;
        }
    }
    const int result = fstat(fd, out);
    if (result == 0 && local_stats == 1) {
        expected = (uint64_t)out->st_size;
        if (!changed && is("truncate") && out->st_size > 0) {
            const int writer = openat(AT_FDCWD, path, O_WRONLY | O_CLOEXEC | O_NOFOLLOW, 0);
            if (writer < 0 || ftruncate(writer, out->st_size - 1) != 0 || close(writer) != 0) abort();
            changed = 1;
        }
    }
    return result;
}
PRIVATE ssize_t trnm_file_read(int fd, void *buffer, size_t size) {
    reads++;
    const unsigned limit = is("eintr-eight") ? 8 : is("eintr-exhausted") ? 9 : is("eintr-once") ? 1 : 0;
    if (interrupts < limit) {
        interrupts++;
        errno = EINTR;
        return -1;
    }
    if (!changed && is("read-ebadf")) {
        consumed(fd);
        changed = 1;
    }
    if (!changed && is("grow") && size == 1 && local_bytes == expected) {
        const int writer = openat(AT_FDCWD, path, O_WRONLY | O_APPEND | O_CLOEXEC | O_NOFOLLOW, 0);
        if (writer < 0 || write(writer, "x", 1) != 1 || close(writer) != 0) abort();
        changed = 1;
    }
    if (is("short") && size > 17) size = 17;
    const ssize_t n = read(fd, buffer, size);
    if (n == 0) eof++;
    if (n > 0) {
        bytes += (uint64_t)n;
        local_bytes += (uint64_t)n;
    }
    return n;
}
PRIVATE int trnm_file_close(int fd) {
    closes++;
    const int result = close(fd);
    if (result == 0) {
        if (live) live--;
        actual_closes++;
    }
    if (!changed && is("close-eio") && result == 0) {
        changed = 1;
        errno = EIO;
        return -1;
    }
    return result;
}
PRIVATE void trnm_file_leaf(uint64_t length, uint64_t status) {
    leaf_calls++;
    leaf_size = length;
    leaf_status = status;
}
PRIVATE void trnm_file_finish(uint64_t status) {
    unsigned residual = 0;
    for (unsigned i = 0; i < 3; i++) {
        if (known[i] >= 0 && fcntl(known[i], F_GETFD) >= 0) residual++;
    }
    const char *log = getenv("TRNM_FINALITY_FILE_TRACE");
    if (!log) return;
    char row[640];
    const int length = snprintf(row, sizeof(row),
        "{\"status\":%llu,\"opens\":%u,\"reads\":%u,\"stats\":%u,\"close_requests\":%u,"
        "\"actual_closes\":%u,\"eof\":%u,\"bytes\":%llu,\"interrupts\":%u,"
        "\"leaf_calls\":%u,\"leaf_size\":%llu,\"leaf_status\":%llu,\"live\":%u,\"residual_fds\":%u}\n",
        (unsigned long long)status, opens, reads, stats, closes, actual_closes, eof,
        (unsigned long long)bytes, interrupts, leaf_calls, (unsigned long long)leaf_size,
        (unsigned long long)leaf_status, live, residual);
    const int fd = openat(AT_FDCWD, log, O_WRONLY | O_CREAT | O_APPEND | O_CLOEXEC | O_NOFOLLOW, 0600);
    if (fd < 0 || length <= 0 || (size_t)length >= sizeof(row) ||
        write(fd, row, (size_t)length) != length || close(fd) != 0) abort();
}
