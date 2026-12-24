#define _GNU_SOURCE
#include "worker_private_resource_custody_v3.h"
#include <errno.h>
#include <fcntl.h>
#include <linux/audit.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

/* A fresh test process denies only munmap(token,4096) for its own actual
 * mapping. No ptrace, privilege grant, global setting, or other process exists
 * in this control. It checks raw cleanup consumption and performs no Rust
 * clock/unwind; the separate Rust histories retain their actual guard checks.
 * A refused setup is a retained test failure, never a skip. */
static int deny_own_token_unmap(const void *token) {
    const uintptr_t address = (uintptr_t)token;
    struct sock_filter instructions[] = {
        BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, arch)),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, AUDIT_ARCH_X86_64, 1, 0),
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_KILL_PROCESS),
        BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, nr)),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, SYS_munmap, 0, 9),
        BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, args[0])),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, (uint32_t)address, 0, 7),
        BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, args[0]) + 4),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, (uint32_t)(address >> 32), 0, 5),
        BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, args[1])),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, 4096, 0, 3),
        BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, args[1]) + 4),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, 0, 0, 1),
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ERRNO | EIO),
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW),
    };
    struct sock_fprog program = {
        .len = (unsigned short)(sizeof instructions / sizeof instructions[0]),
        .filter = instructions,
    };
    if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0) return -1;
    return prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, &program);
}

int main(int argc, char **argv) {
    if (argc != 3) return 1;
    trnm_worker_private_owner_v1 *context = trnm_worker_private_owner_context_v1();
    trnm_worker_private_resource_token_v3 *token = NULL;
    if (trnm_worker_private_resource_acquire_v3(context, (const unsigned char *)argv[1], &token) != 0 || token == NULL) return 2;
    const int64_t original_descriptor = trnm_worker_private_resource_fd_v3(token);
    if (original_descriptor < 0 || original_descriptor > INT32_MAX) return 3;
    const int descriptor = (int)original_descriptor;
    if (deny_own_token_unmap(token) != 0) {
        perror("own-process exact-token seccomp setup refused");
        return 4;
    }
    trnm_worker_private_resource_release_observation_v3 first;
    const uint64_t released = trnm_worker_private_resource_release_v3(token, &first);
    if (released != ((UINT64_C(1) << 32) | EIO)
        || first.magic != UINT64_C(0x33304c4552435057) || first.version != 3
        || first.file_close_return != 0 || first.context_before_close != 1
        || first.context_after_close != 1 || first.fd_after_close != -EBADF
        || first.context_after_release != 0 || first.mapping_release_return != -EIO) return 5;
    unsigned char resident = 0;
    if (mincore(token, 4096, &resident) != 0) return 6;
    int replacement = open(argv[2], O_RDWR | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    if (replacement < 0) return 7;
    if (replacement != descriptor) {
        errno = 0;
        if (fcntl(descriptor, F_GETFD) != -1 || errno != EBADF) return 8;
        if (dup3(replacement, descriptor, O_CLOEXEC) != descriptor) return 9;
        if (close(replacement) != 0) return 10;
        replacement = descriptor;
    }
    struct stat retained;
    if (fstat(replacement, &retained) != 0) return 11;
    trnm_worker_private_resource_release_observation_v3 refused, unchanged;
    memset(&refused, 0xa7, sizeof refused);
    memcpy(&unchanged, &refused, sizeof refused);
    /* The mapping is known still live. This deliberately invalid ownership
     * request verifies refusal; production callers must not retry consumption. */
    const uint64_t refusal = trnm_worker_private_resource_release_v3(token, &refused);
    if (refusal != ((UINT64_C(4) << 32) | 3) || memcmp(&refused, &unchanged, sizeof refused)) return 12;
    struct stat after;
    if (fcntl(replacement, F_GETFD) < 0 || fstat(replacement, &after) != 0
        || after.st_dev != retained.st_dev || after.st_ino != retained.st_ino) return 13;
    unsigned char metadata[144], expected[144];
    memset(metadata, 0xa7, sizeof metadata);
    memcpy(expected, metadata, sizeof metadata);
    if (trnm_worker_private_resource_fd_v3(token) != -1
        || trnm_worker_private_resource_metadata_v3(token, metadata) != ((UINT64_C(4) << 32) | 3)
        || memcmp(metadata, expected, sizeof metadata)
        || trnm_worker_private_resource_context_state_v3(context) != 0) return 14;
    if (close(replacement) != 0) return 15;
    printf("{\"status\":\"PASS\",\"munmap_status\":%llu,\"mapping_release_return\":%lld,"
           "\"inactive_release_status\":%llu,\"consumed_mapping_still_present\":true,"
           "\"replacement_descriptor\":%d,\"replacement_preserved\":true,"
           "\"native_context_released\":true,\"scope\":\"own-process exact-token seccomp\","
           "\"no_new_privs\":true,\"ptrace_used\":false,\"rust_clock_boundary_executed\":false}\n",
           (unsigned long long)released, (long long)first.mapping_release_return,
           (unsigned long long)refusal, descriptor);
    return 0;
}
