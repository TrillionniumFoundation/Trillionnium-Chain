/* Independent C11/C++17 consumer of the complete AArch64 static archive.
 * EXABI001 is only this qualification transport, not a production schema. */
#include "abi.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { LIMIT = 8 << 20, GUARD = 64 };

static void fail(const char *message) {
    fprintf(stderr, "%s\n", message);
    exit(2);
}

static void read_exact(void *destination, size_t length) {
    if (fread(destination, 1, length, stdin) != length) fail("truncated ABI request");
}

static void write_exact(const void *source, size_t length) {
    if (fwrite(source, 1, length, stdout) != length) fail("short ABI response");
}

static uint64_t get_word(void) {
    uint8_t raw[8];
    uint64_t value = 0;
    read_exact(raw, sizeof raw);
    for (size_t i = 0; i < sizeof raw; ++i) value |= (uint64_t)raw[i] << (8 * i);
    return value;
}

static void put_word(uint64_t value, size_t bytes) {
    uint8_t raw[8];
    for (size_t i = 0; i < bytes; ++i) raw[i] = (uint8_t)(value >> (8 * i));
    write_exact(raw, bytes);
}

static size_t extent(uint64_t value) {
    if (value > LIMIT) fail("qualification extent exceeds 8 MiB");
    return (size_t)value;
}

static uint8_t *allocate(size_t length, int fill) {
    uint8_t *value = (uint8_t *)malloc(length);
    if (value == NULL) fail("allocation failed");
    memset(value, fill, length);
    return value;
}

static size_t offset(const uint8_t *base, uint64_t residue) {
    if (residue > 7) fail("invalid pointer residue");
    return 16 + (size_t)((residue + 8 - ((uintptr_t)base & 7)) & 7);
}

static int equal_outside(const uint8_t *before, const uint8_t *after,
                         size_t total, size_t begin, size_t end) {
    return memcmp(before, after, begin) == 0 &&
           memcmp(before + end, after + end, total - end) == 0;
}

int main(void) {
    uint8_t magic[8];
    if (sizeof(size_t) != 8 || sizeof(uintptr_t) != 8) fail("LP64 AArch64 ABI required");
    read_exact(magic, sizeof magic);
    if (memcmp(magic, "EXABI001", 8) != 0) fail("invalid qualification request");
    uint64_t count = get_word();
    if (count == 0 || count > 16384) fail("invalid qualification row count");
    size_t maxima[3];
    for (size_t i = 0; i < 3; ++i) maxima[i] = extent(get_word());
    uint8_t *input = allocate(maxima[0] + GUARD, 0x69);
    uint8_t *output = allocate(maxima[1] + GUARD, 0xa7);
    uint8_t *scratch = allocate(maxima[2] + GUARD, 0xc4);
    uint8_t *input_before = allocate(maxima[0] + GUARD, 0);
    uint8_t *output_before = allocate(maxima[1] + GUARD, 0xa7);
    uint8_t *scratch_before = allocate(maxima[2] + GUARD, 0);
    write_exact("EXRES001", 8); put_word(count, 8);
    for (uint64_t row = 0; row < count; ++row) {
        size_t lengths[3];
        for (size_t i = 0; i < 3; ++i) {
            lengths[i] = extent(get_word());
            if (lengths[i] > maxima[i]) fail("row exceeds declared arena");
        }
        size_t used = extent(get_word());
        uint64_t residues[3];
        for (size_t i = 0; i < 3; ++i) residues[i] = get_word();
        size_t starts[3] = {offset(input, residues[0]), offset(output, residues[1]),
                            offset(scratch, residues[2])};
        memset(input, 0x69, maxima[0] + GUARD);
        memset(output, 0xa7, maxima[1] + GUARD);
        read_exact(input + starts[0], lengths[0]);
        memcpy(input_before, input, maxima[0] + GUARD);
        memcpy(scratch_before, scratch, maxima[2] + GUARD);
        uint32_t status = trnm_executor_schedule_aarch64_hia_v1(
            input + starts[0], lengths[0], output + starts[1], lengths[1],
            scratch + starts[2], lengths[2]);
        uint32_t flags = (uint32_t)(memcmp(input, input_before, maxima[0] + GUARD) == 0);
        flags |= (uint32_t)equal_outside(output_before, output, maxima[1] + GUARD,
                                         starts[1], starts[1] + lengths[1]) << 1;
        flags |= (uint32_t)equal_outside(scratch_before, scratch, maxima[2] + GUARD,
                                         starts[2], starts[2] + lengths[2]) << 2;
        if (used > lengths[2]) used = lengths[2];
        flags |= (uint32_t)equal_outside(scratch_before, scratch, maxima[2] + GUARD,
                                         starts[2], starts[2] + used) << 3;
        flags |= (uint32_t)(memcmp(scratch_before, scratch, maxima[2] + GUARD) == 0) << 4;
        flags |= (uint32_t)(((uintptr_t)(input + starts[0]) & 7) == residues[0]) << 5;
        flags |= (uint32_t)(((uintptr_t)(output + starts[1]) & 7) == residues[1]) << 6;
        flags |= (uint32_t)(((uintptr_t)(scratch + starts[2]) & 7) == residues[2]) << 7;
        put_word(status, 4); put_word(flags, 4); put_word(lengths[1], 8);
        put_word((uintptr_t)(input + starts[0]), 8);
        put_word((uintptr_t)(output + starts[1]), 8);
        put_word((uintptr_t)(scratch + starts[2]), 8);
        write_exact(output + starts[1], lengths[1]);
    }
    if (fgetc(stdin) != EOF) fail("trailing qualification request bytes");
    if (ferror(stdin) || fflush(stdout) != 0) fail("qualification I/O failure");
    free(input); free(output); free(scratch);
    free(input_before); free(output_before); free(scratch_before);
    return 0;
}
