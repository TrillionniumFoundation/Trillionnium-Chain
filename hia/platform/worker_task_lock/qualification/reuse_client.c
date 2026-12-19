#define _GNU_SOURCE 1
#include "../worker_task_lock.h"
#ifndef TRNM_STATIC_TASK_LOCK
#include <dlfcn.h>
#endif
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <unistd.h>

#define CHECK(expression) do { if (!(expression)) { \
    fprintf(stderr, "line %d: %s errno %d\n", __LINE__, #expression, errno); return 1; } } while (0)

#ifndef TRNM_STATIC_TASK_LOCK
static int load(void *image, const char *prefix, const char *operation, void *output, size_t bytes) {
    char name[128];
    int count = snprintf(name, sizeof name, "%s%s_v1", prefix, operation);
    if (count < 0 || (size_t)count >= sizeof name || bytes != sizeof(void *)) return 0;
    void *symbol = dlsym(image, name);
    if (symbol == NULL) return 0;
    memcpy(output, &symbol, bytes);
    return 1;
}
#endif

int main(int argc, char **argv) {
#ifdef TRNM_STATIC_TASK_LOCK
    CHECK(argc == 2);
    trnm_worker_task_lock_acquire_fn acquire = trnm_worker_task_lock_acquire_v1;
    trnm_worker_task_lock_observe_fn observe = trnm_worker_task_lock_snapshot_v1;
    trnm_worker_task_lock_release_fn release = trnm_worker_task_lock_release_v1;
    CHECK(chdir(argv[1]) == 0);
#else
    CHECK(argc == 4);
    const char *prefix = strcmp(argv[2], "native") == 0 ? "trnm_worker_task_lock_" : "trnm_original_task_lock_";
    CHECK(strcmp(argv[2], "native") == 0 || strcmp(argv[2], "original") == 0);
    void *image = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
    CHECK(image != NULL);
    trnm_worker_task_lock_acquire_fn acquire = NULL;
    trnm_worker_task_lock_observe_fn observe = NULL;
    trnm_worker_task_lock_release_fn release = NULL;
    CHECK(load(image, prefix, "acquire", &acquire, sizeof acquire));
    CHECK(load(image, prefix, "snapshot", &observe, sizeof observe));
    CHECK(load(image, prefix, "release", &release, sizeof release));
    CHECK(chdir(argv[3]) == 0);
#endif
    CHECK(mkdir("nested", 0700) == 0);
    const char *sidecar = "nested/.acks.task-18446744073709551615.lock";
    const char retained[] = "already-present lock bytes\n";
    int seed = open(sidecar, O_RDWR | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    CHECK(seed >= 0 && write(seed, retained, sizeof retained) == (ssize_t)sizeof retained);
    CHECK(close(seed) == 0);
    const uint8_t path[] = "nested/acks";
    trnm_worker_task_lock_owner *owner = NULL;
    uint64_t acquired = UINT64_MAX;
    CHECK(acquire(path, sizeof path - 1, UINT64_MAX, &owner, &acquired) == 0 && acquired == 1 && owner != NULL);
    trnm_worker_task_lock_snapshot first;
    CHECK(observe(owner, &first) == 0);
    CHECK(first.magic == UINT64_C(0x314b434f4c4a5754) && first.path_length == strlen(sidecar));
    CHECK(first.writable == 1 && first.create == 1 && first.last_successful_lock_mode == 2);
    CHECK((fcntl((int)first.fd, F_GETFD) & FD_CLOEXEC) != 0);
    CHECK((fcntl((int)first.fd, F_GETFL) & (O_ACCMODE | O_NONBLOCK | O_NOFOLLOW)) == (O_RDWR | O_NONBLOCK | O_NOFOLLOW));
    int duplicate = fcntl((int)first.fd, F_DUPFD_CLOEXEC, 0);
    CHECK(duplicate >= 0);
    int contender = open(sidecar, O_RDWR | O_CLOEXEC);
    CHECK(contender >= 0);
    errno = 0;
    CHECK(flock(contender, LOCK_EX | LOCK_NB) == -1 && (errno == EAGAIN || errno == EWOULDBLOCK));
    trnm_worker_task_lock_owner *sentinel = (trnm_worker_task_lock_owner *)(uintptr_t)0x12345;
    trnm_worker_task_lock_owner *busy = sentinel;
    acquired = UINT64_MAX;
    CHECK(acquire(path, sizeof path - 1, UINT64_MAX, &busy, &acquired) == 0 && acquired == 0 && busy == sentinel);
    trnm_worker_task_lock_owner *independent = NULL;
    CHECK(acquire(path, sizeof path - 1, 0, &independent, &acquired) == 0 && acquired == 1);
    trnm_worker_task_lock_snapshot separate;
    CHECK(observe(independent, &separate) == 0 && separate.ino != first.ino);
    CHECK(release(independent) == 0);
    CHECK(release(owner) == 0);
    errno = 0;
    CHECK(fcntl((int)first.fd, F_GETFD) == -1 && errno == EBADF);
    CHECK(fcntl(duplicate, F_GETFD) >= 0);
    /* The shared description is still live. Success proves explicit Unlock,
     * because closing the original descriptor alone cannot release its lock. */
    CHECK(flock(contender, LOCK_EX | LOCK_NB) == 0);
    CHECK(flock(contender, LOCK_UN) == 0);
    CHECK(close(contender) == 0);
    for (unsigned int index = 0; index < 32; ++index) {
        owner = NULL;
        CHECK(acquire(path, sizeof path - 1, UINT64_MAX, &owner, &acquired) == 0 && acquired == 1);
        trnm_worker_task_lock_snapshot current;
        CHECK(observe(owner, &current) == 0 && current.ino == first.ino && current.dev == first.dev && current.size == sizeof retained);
        CHECK(release(owner) == 0);
    }
    CHECK(close(duplicate) == 0);
    seed = open(sidecar, O_RDONLY | O_CLOEXEC);
    char actual[sizeof retained];
    CHECK(seed >= 0 && read(seed, actual, sizeof actual) == (ssize_t)sizeof actual);
    CHECK(memcmp(actual, retained, sizeof retained) == 0 && close(seed) == 0);
    busy = sentinel;
    acquired = UINT64_MAX;
    CHECK(acquire(NULL, 1, 0, &busy, &acquired) == (UINT64_C(4) << 32));
    CHECK(busy == sentinel && acquired == UINT64_MAX);
    CHECK(release(NULL) == (UINT64_C(4) << 32));
    CHECK(observe(NULL, &first) == (UINT64_C(4) << 32));
#ifndef TRNM_STATIC_TASK_LOCK
    CHECK(dlclose(image) == 0);
#endif
    puts("{\"status\":\"PASS\",\"live_contention\":true,\"independent_tasks\":true,\"retained_dup_explicit_unlock\":true,\"owned_fd_closed\":true,\"stable_inode\":true,\"retained_bytes\":true,\"repeated_owners\":32,\"abi_refusal_unchanged\":true}");
    return 0;
}
