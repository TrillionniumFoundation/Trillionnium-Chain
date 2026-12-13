#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "worker_private_automatic_submission_v2.h"
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

#ifdef __cplusplus
extern "C" {
#endif
void trnm_clock_fixture_set(uint64_t, int64_t, int64_t, int);
#ifdef __cplusplus
}
#endif

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "ownership:%d:%s errno=%d\n", __LINE__, #x, errno); return 1; } } while (0)
typedef const void *(*context_fn)(void);
typedef uint64_t (*automatic_fn)(const void *, const unsigned char *, uint64_t,
                                const unsigned char *, uint64_t, unsigned char *);
typedef uint64_t (*release_fn)(unsigned char *);
static uint64_t word(const unsigned char *raw, size_t at) {
    uint64_t value; memcpy(&value, raw + at, 8); return value;
}
static void put(unsigned char *raw, size_t at, uint64_t value) {
    memcpy(raw + at, &value, 8);
}
static int write_history(const char *text) {
    FILE *file = fopen("journal", "wb");
    if (!file) return 0;
    size_t bytes = strlen(text);
    int okay = fwrite(text, 1, bytes, file) == bytes;
    return fclose(file) == 0 && chmod("journal", 0600) == 0 && okay;
}
static int denied_release_child(release_fn release, unsigned char result[320]) {
    unsigned char before[320]; memcpy(before, result, 320);
    struct sock_filter instructions[] = {
        BPF_STMT(BPF_LD | BPF_W | BPF_ABS, 0),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, 11, 0, 1),
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ERRNO | EIO),
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW),
    };
    struct sock_fprog filter = {4, instructions};
    if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0 ||
        prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, &filter) != 0) return 1;
    if (release(result) != ((UINT64_C(1) << 32) | EIO) ||
        memcmp(before, result, 320) != 0) return 2;
    return 0;
}
int main(int argc, char **argv) {
    CHECK(argc == 3);
    void *library = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
    CHECK(library != NULL);
    context_fn context;
    automatic_fn automatic, legacy;
    release_fn release;
    void *symbol = dlsym(library, "trnm_worker_private_owner_context_v1");
    CHECK(symbol != NULL); memcpy(&context, &symbol, sizeof(context));
    symbol = dlsym(library, "trnm_worker_private_automatic_submission_v2");
    CHECK(symbol != NULL); memcpy(&automatic, &symbol, sizeof(automatic));
    symbol = dlsym(library, "trnm_worker_private_automatic_submission_v1");
    CHECK(symbol != NULL); memcpy(&legacy, &symbol, sizeof(legacy));
    symbol = dlsym(library, "trnm_worker_private_automatic_diagnostic_release_v2");
    CHECK(symbol != NULL); memcpy(&release, &symbol, sizeof(release));
    CHECK(chdir(argv[2]) == 0);
    CHECK(write_history("\"\\u0000\\n\\t\\ud83d\\ude42\"\r\n"));
    unsigned char request[182] = {0};
    memcpy(request, "WARPQ001", 8); put(request, 8, 7);
    put(request, 16, 6); put(request, 24, 64); put(request, 32, 64);
    memcpy(request + 48, "worker", 6);
    for (size_t i = 0; i < 32; ++i) {
        memcpy(request + 54 + i * 2, "ab", 2);
        memcpy(request + 118 + i * 2, "12", 2);
    }
    const unsigned char path[] = "./journal";
    unsigned char guarded[384]; memset(guarded, 0xa7, sizeof(guarded));
    unsigned char *result = guarded + 32;
    trnm_clock_fixture_set(1, 1700000000, 123456789, EIO);
    CHECK(automatic(context(), path, sizeof(path) - 1, request, sizeof(request), result) ==
          ((UINT64_C(3) << 32) | 9));
    for (size_t i = 0; i < 32; ++i) CHECK(guarded[i] == 0xa7 && guarded[352+i] == 0xa7);
    CHECK(word(result, 0) == UINT64_C(0x32304f5455415057) && word(result, 8) == 2);
    CHECK(word(result, 96) == 1 && word(result, 296) > 320);
    const unsigned char *diagnostic = (const unsigned char *)(uintptr_t)word(result, 280);
    size_t length = (size_t)word(result, 296);
    CHECK(diagnostic != NULL && word(diagnostic, 8) == length);
    unsigned char *retained = (unsigned char *)malloc(length);
    CHECK(retained != NULL); memcpy(retained, diagnostic, length);
    /* The returned diagnostic is independent of both the path and subsequent
     * calls. The second automatic call must acquire the released same mutex. */
    CHECK(write_history(""));
    unsigned char second[320];
    CHECK(automatic(context(), path, sizeof(path) - 1, request, sizeof(request), second) == 0);
    CHECK(memcmp(retained, diagnostic, length) == 0);
    CHECK(release(second) == 0 && release(second) == 0);
    unsigned char third[320];
    CHECK(legacy(context(), path, sizeof(path) - 1, request, sizeof(request), third) == 0);
    CHECK(memcmp(third + 128, request + 118, 64) == 0);
    CHECK(memcmp(retained, diagnostic, length) == 0);

    /* Refusal validates metadata before unmapping, and a real munmap error
     * retains the exact owner record so its caller can retry or move it. */
    put(result, 312, 1);
    CHECK(release(result) == ((UINT64_C(4) << 32) | 3));
    CHECK(memcmp(retained, diagnostic, length) == 0);
    put(result, 312, 0);
    pid_t child = fork(); CHECK(child >= 0);
    if (child == 0) _exit(denied_release_child(release, result));
    int status = -1; CHECK(waitpid(child, &status, 0) == child);
    CHECK(WIFEXITED(status) && WEXITSTATUS(status) == 0);
    CHECK(memcmp(retained, diagnostic, length) == 0);

    /* A move invalidates its old record before the sole owner is released. */
    unsigned char moved[320]; memcpy(moved, result, 320); memset(result, 0, 320);
    uintptr_t address = (uintptr_t)word(moved, 280);
    CHECK(release(moved) == 0);
    unsigned char resident = 0;
    errno = 0;
    CHECK(mincore((void *)address, 4096, &resident) == -1 && errno == ENOMEM);
    for (size_t i = 280; i < 320; ++i) CHECK(moved[i] == 0);
    CHECK(release(moved) == 0);
    CHECK(release(result) == ((UINT64_C(4) << 32) | 3));
    CHECK(release(NULL) == ((UINT64_C(4) << 32) | 3));
    free(retained);
    CHECK(dlclose(library) == 0);
    puts("{\"status\":\"PASS\",\"path_and_call_independent_lifetime\":true,\"move_then_release\":true,\"actual_munmap_observed\":true,\"double_release\":true,\"real_munmap_error_preserves_owner\":true,\"same_context_v1_v2_calls\":true,\"caller_canaries\":true}");
    return 0;
}
