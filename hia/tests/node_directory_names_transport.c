/* Transport ownership checks with explicit HIA action fixtures.
 * This executable links the real syscall transport and a test-only step.
 */
#define _GNU_SOURCE
#include <assert.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
enum { CAP = 32768 };
static unsigned mode, calls;
static int opened;
extern uint64_t trnm_node_directory_names_hia_v1(uint8_t *, size_t, uint64_t *);
static uint64_t word(const uint8_t *p, size_t at) {
    uint64_t v; memcpy(&v, p + at, 8); return v;
}
static void put(uint8_t *p, size_t at, uint64_t v) { memcpy(p + at, &v, 8); }
uint32_t trnm_node_directory_names_step_hia_v1(
    const uint8_t *input, size_t input_len,
    uint8_t *output, size_t output_len, uint8_t *scratch, size_t scratch_len) {
    (void)scratch;
    assert(input_len >= 64 && output_len == 80 && scratch_len == 0);
    ++calls;
    uint32_t phase; memcpy(&phase, input + 4, 4);
    uint64_t a[10] = {0, 0, 0, 0, UINT64_MAX, 0, 0, 0, 0, 0};
    if (mode == 4 || mode == 5) return UINT32_MAX;
    if (phase == 0) {
        uint64_t open_action[10] = {1, 257, 0, 1, UINT64_MAX, 0, 0, 0, 591872, (uint64_t)-100};
        memcpy(a, open_action, sizeof(a));
    } else if (phase == 1) {
        opened = (int)word(input, 40); assert(opened >= 0);
        if (mode == 0) return UINT32_MAX;
        uint64_t stat_action[10] = {2, 5, 0, 2, (uint64_t)opened, 0, 0, 0, 0, 0};
        memcpy(a, stat_action, sizeof(a));
        if (mode == 1) a[4] += 1; // A response may never substitute another fd.
    } else if (phase == 2) {
        assert(word(input, 40) == 0);
        if (mode == 2) {
            a[4] = opened; a[5] = 32767; // Invalid open result must close own fd.
        } else {
            assert(mode == 3);
            uint64_t cleanup[10] = {4, 3, 13, 7, (uint64_t)opened, 0, 0, 0, 0, 0};
            memcpy(a, cleanup, sizeof(a));
        }
    } else if (phase == 7) {
        assert(mode == 3 && word(input, 48) == 13 && word(input, 40) == 0);
        a[2] = 13;
    } else if (phase == 5) {
        assert(mode == 6);
        uint64_t close_action[10] = {4, 3, 0, 6, word(input, 8), 0, 0, 0, 0, 0};
        memcpy(a, close_action, sizeof(a));
    } else {
        assert(phase == 6 && mode == 6);
        return UINT32_MAX; // Descriptor already closed; never repeat close.
    }
    memcpy(output, a, sizeof(a));
    return 0;
}
static void init(uint8_t *frame, size_t size, unsigned phase, int fd, uint64_t capacity) {
    memset(frame, 0, size); memcpy(frame, "NDN1", 4);
    memcpy(frame + 4, &phase, 4); put(frame, 8, (uint64_t)fd); put(frame, 16, capacity);
}
int main(void) {
    const char *path = getenv("TRNM_DIRECTORY_NAMES_FIXTURE"); assert(path);
    size_t length = 64 + strlen(path) + 1;
    uint8_t *frame = calloc(1, length > 64 + CAP ? length : 64 + CAP); assert(frame);
    for (mode = 0; mode <= 3; ++mode) {
        init(frame, length, 0, -1, 0); memcpy(frame + 64, path, strlen(path) + 1);
        uint64_t out[8]; for (size_t n = 0; n < 8; ++n) out[n] = UINT64_MAX;
        calls = 0; opened = -1;
        uint64_t status = trnm_node_directory_names_hia_v1(frame, length, out + 1);
        assert(status == (mode == 3 ? 13 : UINT64_C(4294967297)));
        for (size_t n = 0; n < 8; ++n) assert(out[n] == UINT64_MAX);
        assert(opened >= 0 && fcntl(opened, F_GETFD) == -1);
        assert(calls == (mode <= 1 ? 2u : mode == 2 ? 3u : 4u));
    }
    for (mode = 4; mode <= 6; ++mode) {
        int fd = open(path, O_RDONLY | O_DIRECTORY | O_CLOEXEC); assert(fd >= 0);
        size_t size = mode == 4 ? 64 + CAP : 64;
        init(frame, size, mode == 4 ? 3 : 5, fd, mode == 4 ? CAP : 0);
        uint64_t out[8]; for (size_t n = 0; n < 8; ++n) out[n] = UINT64_MAX;
        calls = 0;
        assert(trnm_node_directory_names_hia_v1(frame, size, out + 1) == UINT64_C(4294967297));
        for (size_t n = 0; n < 8; ++n) assert(out[n] == UINT64_MAX);
        if (mode == 6) {
            assert(calls == 2 && fcntl(fd, F_GETFD) == -1);
        } else {
            assert(calls == 1 && fcntl(fd, F_GETFD) >= 0); assert(close(fd) == 0);
        }
    }
    free(frame);
    puts("{\"status\":\"PASS\",\"ownership_cases\":7,\"caller_fd_closed_on_refusal\":false}");
    return 0;
}
