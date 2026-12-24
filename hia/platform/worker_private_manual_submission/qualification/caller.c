#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#define main retained_raw_manual_observer_main
#include "../worker_private_manual_append/qualification/caller.c"
#undef main
#include "caller_common.h"

int main(int argc, char **argv) {
    CHECK(argc == 13);
    struct input_span path, request;
    CHECK(read_owned(argv[4], &path)); CHECK(read_owned(argv[5], &request));
    struct typed_owner owner;
    CHECK(load_typed_owner(argv[1], argv[2], &owner)); CHECK(chdir(argv[3]) == 0);
    const int held_count = atoi(argv[7]); CHECK(held_count >= 0 && held_count <= 4);
    int held[4]; for (int i = 0; i < held_count; ++i) { held[i] = dup(2); CHECK(held[i] >= 0); }
    uint64_t baseline = descriptor_mask(); CHECK((baseline & 7) == 7);
    int file_fd = -1, parent_fd = -1;
    for (int fd = 0; fd < 64; ++fd) if (!(baseline & (UINT64_C(1) << fd))) {
        if (file_fd < 0) file_fd = fd; else { parent_fd = fd; break; }
    }
    CHECK(file_fd >= 0 && parent_fd >= 0);
    const uint64_t path_hash = input_hash(&path), request_hash = input_hash(&request);
    trnm_clock_fixture_set(strtoull(argv[8], NULL, 10), strtoll(argv[9], NULL, 10),
                           strtoll(argv[10], NULL, 10), EIO);
    CHECK(strcmp(argv[12], "ordinary") == 0);
    CHECK(install_fault(atoi(argv[6]), file_fd, parent_fd, strtoull(argv[11], NULL, 10)));
    unsigned char guarded[320]; memset(guarded, 0xa7, sizeof(guarded));
    unsigned char *result = guarded + 32;
    char message[4096]; uint64_t status;
    CHECK(invoke_typed(&owner, path.allocation + 32, path.bytes, request.allocation + 32, request.bytes,
                       &status, result, message, sizeof(message)));
    CHECK(canaries(&path) && canaries(&request));
    CHECK(path_hash == input_hash(&path) && request_hash == input_hash(&request));
    for (size_t i = 0; i < 32; ++i) CHECK(guarded[i] == 0xa7 && guarded[288 + i] == 0xa7);
    const uint64_t header[] = {UINT64_C(0x313053424f53504d), status, strlen(message), baseline,
        descriptor_mask(), (uint64_t)file_fd, (uint64_t)parent_fd, trnm_clock_fixture_calls()};
    CHECK(fwrite(header, sizeof(header), 1, stdout) == 1);
    CHECK(fwrite(result, 256, 1, stdout) == 1);
    CHECK(fwrite(message, 1, strlen(message), stdout) == strlen(message)); CHECK(fflush(stdout) == 0);
    CHECK(munmap(path.allocation, path.mapped) == 0); CHECK(munmap(request.allocation, request.mapped) == 0);
    for (int i = 0; i < held_count; ++i) CHECK(close(held[i]) == 0);
    CHECK(dlclose(owner.raw.library) == 0);
    return 0;
}
