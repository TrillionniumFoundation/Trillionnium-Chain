#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#include "worker_journal_read/worker_journal_read.h"

static void need(int ok, const char *message) {
    if (!ok) { fprintf(stderr, "%s\n", message); exit(2); }
}
#define LOAD(type, name, offset) \
    type name; do { \
        void *address = image + (offset); \
        need(sizeof(name) == sizeof(address), "function pointer width"); \
        memcpy(&name, &address, sizeof(name)); \
    } while (0)

int main(int argc, char **argv) {
    need(argc == 3, "image and owned fixture directory required");
    const int image_fd = open(argv[1], O_RDONLY | O_CLOEXEC);
    need(image_fd >= 0, "open image");
    uint8_t *image = (uint8_t *)mmap(NULL, @IMAGE_BYTES@, PROT_READ | PROT_WRITE, MAP_PRIVATE, image_fd, 0);
    need(image != MAP_FAILED, "map image");
    need(mprotect(image, @RX_BYTES@, PROT_READ | PROT_EXEC) == 0, "image RX pages");
    LOAD(trnm_worker_journal_read_raw_fn, read_raw, @READ_RAW@);
    LOAD(trnm_worker_journal_read_fd_fn, read_fd, @READ_FD@);
    LOAD(trnm_worker_journal_read_view_fn, view, @VIEW@);
    LOAD(trnm_worker_journal_read_snapshot_fn, snapshot, @SNAPSHOT@);
    LOAD(trnm_worker_journal_read_copy_chunk_fn, copy_chunk, @COPY_CHUNK@);
    LOAD(trnm_worker_journal_read_release_fn, release, @RELEASE@);
    char path[4096];
    int count = snprintf(path, sizeof(path), "%s/journal-\375", argv[2]);
    need(count > 0 && (size_t)count < sizeof(path), "raw Unix path capacity");
    const uint8_t fixture[] = "one\r\n two\n";
    const uint64_t length = sizeof(fixture)-1;
    int fd = open(path, O_RDWR | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    need(fd >= 0, "create owned fixture");
    need(write(fd, fixture, length) == (ssize_t)length, "write complete fixture");
    trnm_worker_journal_read_owner *first = NULL, *second = NULL;
    trnm_worker_journal_read_utf8_error detail = {123, 456};
    need(read_raw((const uint8_t *)path, (uint64_t)count, &first, &detail) == 0 && first != NULL,
         "read_raw");
    need(detail.valid_up_to == 123 && detail.error_len == 456, "success preserves UTF8 detail");
    need(lseek(fd, 7, SEEK_SET) == 7, "set borrowed offset");
    need(read_fd(fd, &second, &detail) == 0 && second != NULL && first != second,
         "independent borrowed result");
    need(lseek(fd, 0, SEEK_CUR) == (off_t)length && fcntl(fd, F_GETFD) >= 0,
         "borrowed fd retained and offset changed by actual read");
    trnm_worker_journal_read_owner *unchanged = second;
    need(read_fd(-1, &unchanged, &detail) == (UINT64_C(4) << 32) && unchanged == second,
         "invalid fd leaves output untouched");
    need(close(fd) == 0 && unlink(path) == 0, "drop borrowed source");
    memset(path, 0xa5, sizeof(path));
    trnm_worker_journal_read_owner *owners[] = {first, second};
    for (size_t i = 0; i < 2; ++i) {
        const uint8_t *data = NULL;
        uint64_t bytes = 0;
        trnm_worker_journal_read_snapshot snap;
        memset(&snap, 0xa5, sizeof(snap));
        need(view(owners[i], &data, &bytes) == 0 && bytes == length
             && memcmp(data, fixture, length) == 0, "view retains original bytes after unlink");
        need(snapshot(owners[i], &snap) == 0 && snap.data_length == length
             && snap.nonblank_rows == 2 && snap.read_only == 1
             && snap.byte_limit == UINT64_C(67108864) && snap.record_limit == 100000,
             "public snapshot fields");
        uint8_t output[32];
        memset(output, 0xa5, sizeof(output));
        uint64_t written = 99;
        need(copy_chunk(owners[i], 2, output, sizeof(output), &written) == 0
             && written == length-2 && memcmp(output, fixture+2, length-2) == 0,
             "bounded chunk data");
        for (size_t j = (size_t)written; j < sizeof(output); ++j)
            need(output[j] == 0xa5, "chunk capacity canary");
        need(copy_chunk(owners[i], length, NULL, 0, &written) == 0 && written == 0,
             "zero capacity end");
        written = 99;
        need(copy_chunk(owners[i], length+1, output, sizeof(output), &written) == (UINT64_C(4) << 32)
             && written == 99, "invalid offset output atomicity");
        unsigned char residency = 0;
        need(mincore(owners[i], 4096, &residency) == 0, "live independent mapping");
        need(release(owners[i]) == 0, "release independent owner");
        errno = 0;
        need(mincore(owners[i], 4096, &residency) == -1 && errno == ENOMEM, "actual result unmap");
    }
    need(munmap(image, @IMAGE_BYTES@) == 0 && close(image_fd) == 0, "release code mapping");
    printf("{\"status\":\"PASS\",\"language\":\"%s\","
           "\"independent_results\":true,\"raw_unix_path\":true,"
           "\"borrowed_fd_retained\":true,\"offset_preserved\":true,"
           "\"retained_after_unlink\":true,\"chunk_bounds\":true,\"actual_unmap\":true}\n",
           TRNM_CALLER_LANGUAGE);
    return 0;
}
