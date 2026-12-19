#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "caller_common.h"
#include <fcntl.h>
#include <signal.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/mman.h>
#include <unistd.h>
#include <linux/audit.h>
#include <linux/filter.h>
#include <linux/seccomp.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr,"caller:%d:%s errno=%d\n",__LINE__,#x,errno); return 1; } } while(0)
struct input_span { unsigned char *allocation; size_t bytes; size_t mapped; };
static int read_owned(const char *path, struct input_span *span) {
    FILE *file = fopen(path, "rb");
    if (file == NULL) return 0;
    struct stat metadata;
    if (fstat(fileno(file), &metadata) != 0 || metadata.st_size < 0 ||
        (uint64_t)metadata.st_size > SIZE_MAX - 4160) { fclose(file); return 0; }
    span->bytes = (size_t)metadata.st_size;
    span->mapped = (span->bytes + 64 + 4095) & ~(size_t)4095;
    span->allocation = (unsigned char *)mmap(NULL, span->mapped, PROT_READ | PROT_WRITE,
                                            MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (span->allocation == MAP_FAILED) { fclose(file); return 0; }
    memset(span->allocation, 0xc7, 32);
    memset(span->allocation + 32 + span->bytes, 0xc7, 32);
    int okay = fread(span->allocation + 32, 1, span->bytes, file) == span->bytes && fgetc(file) == EOF;
    return fclose(file) == 0 && okay && mprotect(span->allocation, span->mapped, PROT_READ) == 0;
}
static int canaries(const struct input_span *span) {
    for (size_t i = 0; i < 32; ++i)
        if (span->allocation[i] != 0xc7 || span->allocation[32 + span->bytes + i] != 0xc7) return 0;
    return 1;
}
static uint64_t input_hash(const struct input_span *span) {
    uint64_t value = UINT64_C(14695981039346656037);
    for (size_t i = 0; i < span->bytes; ++i) value = (value ^ span->allocation[32+i]) * UINT64_C(1099511628211);
    return value;
}
static uint64_t descriptor_mask(void) {
    uint64_t mask = 0;
    for (int fd = 0; fd < 64; ++fd) {
        char path[64], target[4096];
        int length = snprintf(path, sizeof(path), "/proc/self/fd/%d", fd);
        if (length > 0 && (size_t)length < sizeof(path) && readlink(path, target, sizeof(target)) >= 0)
            mask |= UINT64_C(1) << fd;
    }
    return mask;
}
static size_t instructions;
static struct sock_filter program[64];
static void emit(unsigned short code, unsigned char yes, unsigned char no, unsigned int value) {
    struct sock_filter instruction = {code, yes, no, value};
    program[instructions++] = instruction;
}
static void deny(int number, int argument, unsigned int mask, unsigned int value, unsigned int error) {
    emit(BPF_LD | BPF_W | BPF_ABS, 0, 0, 0);
    emit(BPF_JMP | BPF_JEQ | BPF_K, 0, argument < 0 ? 1 : 4, (unsigned int)number);
    if (argument >= 0) {
        emit(BPF_LD | BPF_W | BPF_ABS, 0, 0, 16 + (unsigned int)argument * 8);
        emit(BPF_ALU | BPF_AND | BPF_K, 0, 0, mask);
        emit(BPF_JMP | BPF_JEQ | BPF_K, 0, 1, value);
    }
    emit(BPF_RET | BPF_K, 0, 0, SECCOMP_RET_ERRNO | error);
}
static int install_fault(int mode, int file_fd, int parent_fd, size_t limit_bytes) {
    if (mode == 0) return 1;
    if (mode == 18 || mode == 19) {
        struct rlimit limit;
        limit.rlim_cur = limit.rlim_max = mode == 18 ? 3 : (rlim_t)limit_bytes;
        return signal(SIGXFSZ, SIG_IGN) != SIG_ERR && setrlimit(RLIMIT_FSIZE, &limit) == 0;
    }
    instructions = 0;
    emit(BPF_LD | BPF_W | BPF_ABS, 0, 0, 4);
    emit(BPF_JMP | BPF_JEQ | BPF_K, 1, 0, AUDIT_ARCH_X86_64);
    emit(BPF_RET | BPF_K, 0, 0, SECCOMP_RET_KILL_PROCESS);
    switch (mode) {
    case 1: deny(83, -1, 0, 0, EACCES); break;
    case 2: deny(257, 2, UINT32_MAX, 0xa8442, EACCES); break;
    case 3: deny(73, -1, 0, 0, EINTR); break;
    case 4: deny(332, 2, UINT32_MAX, 0x1000, EIO); deny(5, 0, UINT32_MAX, (unsigned int)file_fd, EIO); break;
    case 5: deny(8, -1, 0, 0, EIO); break;
    case 6: deny(0, 0, UINT32_MAX, (unsigned int)file_fd, EIO); break;
    case 7: deny(1, 0, UINT32_MAX, (unsigned int)file_fd, EIO); break;
    case 8: deny(74, 0, UINT32_MAX, (unsigned int)file_fd, EIO); break;
    case 9: deny(332, 2, UINT32_MAX, 0x100, ENOENT); deny(262, 3, UINT32_MAX, 0x100, ENOENT); break;
    case 10: deny(257, 2, UINT32_MAX, 0x80000, EACCES); break;
    case 11: deny(74, 0, UINT32_MAX, (unsigned int)parent_fd, EIO); break;
    case 12: deny(332, -1, 0, 0, ENOSYS); break;
    case 13: deny(3, 0, UINT32_MAX, (unsigned int)file_fd, EIO); break;
    case 14: deny(3, 0, UINT32_MAX, (unsigned int)parent_fd, EIO); break;
    case 15: deny(72, 0, UINT32_MAX, (unsigned int)file_fd, EACCES); break;
    case 16: deny(1, 0, UINT32_MAX, (unsigned int)file_fd, 0); break;
    case 17: deny(0, 0, UINT32_MAX, (unsigned int)file_fd, 0); break;
    case 20: deny(257, 2, UINT32_MAX, 0xa8442, EINTR); break;
    case 21: deny(73, -1, 0, 0, EACCES); break;
    default: return 0;
    }
    emit(BPF_RET | BPF_K, 0, 0, SECCOMP_RET_ALLOW);
    struct sock_fprog filter = {(unsigned short)instructions, program};
    return prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) == 0 && prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, &filter) == 0;
}
int main(int argc, char **argv) {
    CHECK(argc == 12);
    struct input_span path, line;
    CHECK(read_owned(argv[4], &path)); CHECK(read_owned(argv[5], &line));
    struct automatic_owner owner;
    CHECK(load_automatic(argv[1], argv[2], &owner)); CHECK(chdir(argv[3]) == 0);
    const int held_count = atoi(argv[7]); CHECK(held_count >= 0 && held_count <= 4);
    int held[4]; for (int i = 0; i < held_count; ++i) { held[i] = dup(2); CHECK(held[i] >= 0); }
    uint64_t baseline = descriptor_mask();
    CHECK((baseline & 7) == 7);
    int file_fd = -1, parent_fd = -1;
    for (int fd = 0; fd < 64; ++fd) if (!(baseline & (UINT64_C(1) << fd))) {
        if (file_fd < 0) file_fd = fd; else { parent_fd = fd; break; }
    }
    CHECK(file_fd >= 0 && parent_fd >= 0);
    const uint64_t path_hash = input_hash(&path), line_hash = input_hash(&line);
    trnm_clock_fixture_set((uint64_t)strtoull(argv[8], NULL, 10),
        (int64_t)strtoll(argv[9], NULL, 10), (int64_t)strtoll(argv[10], NULL, 10), EIO);
    CHECK(install_fault(atoi(argv[6]), file_fd, parent_fd, (size_t)strtoull(argv[11], NULL, 10)));
    unsigned char result[320];
    char message[4096]; uint64_t status;
    CHECK(invoke_automatic(&owner, path.allocation + 32, path.bytes, line.allocation + 32, line.bytes,
                       &status, result, message, sizeof(message)));
    CHECK(canaries(&path) && canaries(&line));
    CHECK(path_hash == input_hash(&path) && line_hash == input_hash(&line));
    const uint64_t header[] = {UINT64_C(0x313053424f415057), status, strlen(message),
                              baseline, descriptor_mask(), (uint64_t)file_fd, (uint64_t)parent_fd, trnm_clock_fixture_calls()};
    CHECK(fwrite(header, sizeof(header), 1, stdout) == 1);
    CHECK(fwrite(&result, sizeof(result), 1, stdout) == 1);
    CHECK(fwrite(message, 1, strlen(message), stdout) == strlen(message)); CHECK(fflush(stdout) == 0);
    CHECK(munmap(path.allocation, path.mapped) == 0); CHECK(munmap(line.allocation, line.mapped) == 0);
    for (int i = 0; i < held_count; ++i) CHECK(close(held[i]) == 0);
    CHECK(dlclose(owner.manual.library) == 0);
    return 0;
}
