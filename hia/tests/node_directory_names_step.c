/* Functional ABI and linux_dirent64 conformance for the exact native HIA.
 * Fixture records are explicit test data, including records the kernel never
 * normally emits. No conclusion about arbitrary kernel payloads is implied.
 */
#include <assert.h>
#include <inttypes.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

enum { HEADER = 64, CAP = 32768, OUTPUT = 80, GUARD = 16 };
static const uint64_t NONE = UINT64_MAX;
static const uint64_t PATH_NUL = UINT64_C(4294967298);
static const uint64_t EOS = UINT64_C(4294967299);
static uint64_t cases;
extern uint32_t trnm_node_directory_names_step_hia_v1(
    const uint8_t *, size_t, uint8_t *, size_t, uint8_t *, size_t);
static uint8_t frame[HEADER + CAP];

static void set(uint8_t *p, size_t at, size_t width, uint64_t v) {
    for (size_t n = 0; n < width; ++n) p[at + n] = (uint8_t)(v >> (8 * n));
}
static uint64_t get(const uint8_t *p, size_t at) {
    uint64_t v = 0;
    for (size_t n = 0; n < 8; ++n) v |= (uint64_t)p[at + n] << (8 * n);
    return v;
}
static void start(uint32_t phase, uint64_t fd, uint64_t capacity) {
    memset(frame, 0, sizeof(frame));
    memcpy(frame, "NDN1", 4);
    set(frame, 4, 4, phase); set(frame, 8, 8, fd); set(frame, 16, 8, capacity);
}
static void check(size_t length, size_t capacity, uint32_t rc, const uint64_t *want) {
    uint8_t output[GUARD + OUTPUT + GUARD], original[sizeof(frame)], scratch[1];
    assert(length <= sizeof(frame) && capacity <= OUTPUT);
    memcpy(original, frame, sizeof(frame));
    memset(output, 0xa7, sizeof(output)); scratch[0] = 0x93;
    uint32_t actual = trnm_node_directory_names_step_hia_v1(
        frame, length, output + GUARD, capacity, scratch, 0);
    assert(actual == rc);
    assert(memcmp(frame, original, sizeof(frame)) == 0 && scratch[0] == 0x93);
    for (size_t n = 0; n < GUARD; ++n) {
        assert(output[n] == 0xa7);
        assert(output[GUARD + OUTPUT + n] == 0xa7);
    }
    if (rc == 0) {
        assert(want != NULL);
        for (size_t n = 0; n < 10; ++n) {
            if (get(output + GUARD, n * 8) != want[n]) {
                fprintf(stderr, "case=%" PRIu64 " word=%zu actual=%" PRIu64 " want=%" PRIu64 "\n",
                    cases, n, get(output + GUARD, n * 8), want[n]);
                abort();
            }
        }
    } else {
        for (size_t n = GUARD; n < GUARD + OUTPUT; ++n) assert(output[n] == 0xa7);
    }
    ++cases;
}
static void action(size_t size, const uint64_t a[10]) { check(size, OUTPUT, 0, a); }
static void invalid(size_t size) { check(size, OUTPUT, UINT32_MAX, NULL); }
static void error(size_t size, uint64_t e) {
    const uint64_t a[10] = {0, 0, e, 0, NONE, 0, 0, 0, 0, 0}; action(size, a);
}
static size_t record(size_t at, const uint8_t *name, size_t length, size_t padding,
                     uint64_t inode, uint8_t kind) {
    size_t size = 20 + length + padding;
    assert(at + size <= CAP && size <= UINT16_MAX);
    uint8_t *p = frame + HEADER + at;
    memset(p, 0xcc, size);
    set(p, 0, 8, inode); set(p, 8, 8, UINT64_MAX - at);
    set(p, 16, 2, size); p[18] = kind;
    memcpy(p + 19, name, length); p[19 + length] = 0;
    return size;
}
static void read_request(size_t size, uint64_t fd, uint64_t valid) {
    const uint64_t a[10] = {3, 217, 0, 4, fd, CAP, valid, valid, 0, 0};
    action(size, a);
}
static void path_cases(void) {
    start(0, NONE, 0); memcpy(frame + HEADER, "a", 2);
    const uint64_t a[10] = {1, 257, 0, 1, NONE, 0, 0, 0, 591872, (uint64_t)-100};
    action(66, a);
    for (size_t n = 0; n < OUTPUT; ++n) check(66, n, UINT32_MAX - 1, NULL);
    for (size_t n = 0; n < HEADER; ++n) invalid(n);
    for (size_t at = 16; at <= 56; at += 8) {
        set(frame, at, 8, 1); invalid(66); set(frame, at, 8, 0);
    }
    set(frame, 8, 8, 0); invalid(66); set(frame, 8, 8, NONE);
    frame[0] ^= 1; invalid(66); frame[0] ^= 1;
    set(frame, 4, 4, 8); invalid(66); set(frame, 4, 4, 0);
    frame[65] = 1; invalid(66); frame[65] = 0;
    frame[64] = 0; error(65, 2); error(66, PATH_NUL);
    frame[64] = 0xff; action(66, a);
    memset(frame + HEADER, 'q', CAP - 1); frame[sizeof(frame) - 1] = 0;
    action(sizeof(frame), a);
}
static void open_result_cases(void) {
    const uint64_t fds[] = {0, 1, 19, INT32_MAX};
    for (size_t n = 0; n < sizeof(fds) / sizeof(fds[0]); ++n) {
        start(1, NONE, 0); set(frame, 40, 8, fds[n]);
        const uint64_t a[10] = {2, 5, 0, 2, fds[n], 0, 0, 0, 0, 0};
        action(64, a); invalid(65);
    }
    const unsigned errors[] = {1, 2, 4, 5, 9, 13, 20, 24, 36, 40, 4095};
    for (size_t n = 0; n < sizeof(errors) / sizeof(errors[0]); ++n) {
        start(1, NONE, 0); set(frame, 40, 8, (uint64_t)-(int64_t)errors[n]);
        error(64, errors[n]);
    }
    start(1, NONE, 0); set(frame, 40, 8, UINT64_C(2147483648)); invalid(64);
    set(frame, 40, 8, (uint64_t)-4096); invalid(64);
    const uint64_t blocks[] = {0, 1, 4096, 32767, 32768, 65536, 1048576, 1048577, NONE};
    for (size_t n = 0; n < sizeof(blocks) / sizeof(blocks[0]); ++n) {
        start(2, 0, 0); set(frame, 64 + 24, 4, 0040755);
        set(frame, 64 + 56, 8, blocks[n]);
        uint64_t cap = blocks[n] < 32768 ? 32768 : blocks[n] > 1048576 ? 1048576 : blocks[n];
        const uint64_t a[10] = {0, 0, 0, 0, 0, cap, 0, 0, 0, 0};
        action(208, a);
    }
    start(2, 9, 0); set(frame, 64 + 24, 4, 0100644);
    const uint64_t notdir[10] = {4, 3, 20, 7, 9, 0, 0, 0, 0, 0};
    action(208, notdir);
    set(frame, 40, 8, (uint64_t)-4);
    const uint64_t interrupted[10] = {4, 3, 4, 7, 9, 0, 0, 0, 0, 0};
    action(208, interrupted);
    invalid(207); invalid(209);
    set(frame, 40, 8, 1); invalid(208);
}
static void close_cases(void) {
    for (uint32_t p = 5; p <= 7; ++p) {
        start(p, 0, 0);
        if (p == 5) {
            const uint64_t a[10] = {4, 3, 0, 6, 0, 0, 0, 0, 0, 0}; action(64, a);
            set(frame, 40, 8, 1); invalid(64);
        } else {
            if (p == 7) set(frame, 48, 8, 13);
            const uint64_t a[10] = {0, 0, p == 7 ? 13 : 0, 0, NONE, 0, 0, 0, 0, 0};
            action(64, a);
            set(frame, 40, 8, (uint64_t)-4); action(64, a);
            set(frame, 40, 8, (uint64_t)-4095); action(64, a);
            set(frame, 40, 8, (uint64_t)-4096); invalid(64);
            set(frame, 40, 8, 1); invalid(64);
        }
        invalid(65);
    }
    start(7, 4, 0); invalid(64);
    set(frame, 48, 8, 4096); invalid(64);
}
static void read_result_cases(void) {
    start(3, 0, CAP); read_request(sizeof(frame), 0, 0);
    invalid(sizeof(frame) - 1);
    set(frame, 16, 8, CAP - 1); invalid(sizeof(frame));
    start(3, 0, CAP); set(frame, 24, 8, 1); invalid(sizeof(frame));
    start(4, 7, CAP); error(sizeof(frame), EOS);
    set(frame, 40, 8, (uint64_t)-2); error(sizeof(frame), EOS);
    set(frame, 40, 8, (uint64_t)-4); error(sizeof(frame), 4);
    set(frame, 40, 8, (uint64_t)-4095); error(sizeof(frame), 4095);
    set(frame, 40, 8, (uint64_t)-4096); invalid(sizeof(frame));
    set(frame, 40, 8, CAP + 1); invalid(sizeof(frame));
    set(frame, 40, 8, 19); invalid(sizeof(frame));
}
static void record_cases(void) {
    const uint8_t *names[] = {(const uint8_t *)"", (const uint8_t *)"x",
        (const uint8_t *)".x", (const uint8_t *)"..x", (const uint8_t *)"...",
        (const uint8_t *)"/", (const uint8_t *)"\xff\x80z"};
    const size_t lengths[] = {0, 1, 2, 3, 3, 1, 3};
    for (size_t n = 0; n < sizeof(names) / sizeof(names[0]); ++n) {
        for (size_t pad = 0; pad < 17; ++pad) {
            start(3, 12, CAP);
            size_t first = record(0, (const uint8_t *)".", 1, 0, 0, 255);
            size_t second = record(first, (const uint8_t *)"..", 2, 3, 0, 0);
            size_t offset = first + second;
            size_t end = offset + record(offset, names[n], lengths[n], pad, 0, 255);
            set(frame, 32, 8, end);
            const uint64_t a[10] = {0, 0, 0, 0, 12, CAP, end, end, offset + 19, lengths[n]};
            action(sizeof(frame), a);
            set(frame, 4, 4, 4); set(frame, 32, 8, 0); set(frame, 40, 8, end);
            action(sizeof(frame), a);
        }
    }
    for (size_t length = 1; length <= 255; ++length) {
        uint8_t name[255]; memset(name, 'A' + (length % 26), length);
        start(3, 0, CAP);
        size_t end = record(0, name, length, length % 8, 0, length % 256);
        set(frame, 32, 8, end);
        const uint64_t a[10] = {0, 0, 0, 0, 0, CAP, end, end, 19, length};
        action(sizeof(frame), a);
        /* No byte past the declared record may serve as a terminator. */
        memset(frame + HEADER + 19, 'z', end - 19); invalid(sizeof(frame));
    }
    start(3, 1, CAP);
    size_t end = record(0, (const uint8_t *)".", 1, 0, 1, 4);
    end += record(end, (const uint8_t *)"..", 2, 0, 1, 4);
    set(frame, 32, 8, end); read_request(sizeof(frame), 1, end);
    start(3, 1, CAP);
    end = record(0, (const uint8_t *)"q", 1, 0, 0, 0); set(frame, 32, 8, end);
    for (unsigned reclen = 0; reclen < 20; ++reclen) {
        set(frame, 64 + 16, 2, reclen); invalid(sizeof(frame));
    }
    set(frame, 64 + 16, 2, end + 1); invalid(sizeof(frame));
    start(3, 1, CAP); set(frame, 24, 8, 8); set(frame, 32, 8, 8);
    read_request(sizeof(frame), 1, 8);
}
int main(void) {
    _Static_assert(sizeof(struct stat) == 144, "fstat extent");
    _Static_assert(offsetof(struct stat, st_mode) == 24, "fstat mode offset");
    _Static_assert(offsetof(struct stat, st_blksize) == 56, "fstat block-size offset");
    path_cases(); open_result_cases(); close_cases(); read_result_cases(); record_cases();
    printf("{\"status\":\"PASS\",\"step_cases\":%" PRIu64 ",\"fstat_bytes\":144,"
           "\"name_offset_base\":\"payload\",\"all_input_and_output_guards\":true}\n", cases);
    return 0;
}
