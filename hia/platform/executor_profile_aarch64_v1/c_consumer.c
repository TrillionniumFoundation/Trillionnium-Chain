/* Actual C11/C++17 borrowed-span ABI and guard consumer. */
#include "abi.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define LIMIT (8u << 20)
#define GUARD 64u

static void fail(void) { fputs("invalid qualification transport\n", stderr); exit(2); }
static void read_exact(void *data, size_t bytes) {
    if (bytes && fread(data, 1, bytes, stdin) != bytes) fail();
}
static void write_exact(const void *data, size_t bytes) {
    if (bytes && fwrite(data, 1, bytes, stdout) != bytes) fail();
}
static uint64_t word(void) {
    uint8_t b[8]; uint64_t v = 0; read_exact(b, 8);
    for (unsigned i = 0; i < 8; ++i) v |= (uint64_t)b[i] << (8u * i);
    return v;
}
static void put64(uint64_t v) {
    uint8_t b[8]; for (unsigned i = 0; i < 8; ++i) b[i] = (uint8_t)(v >> (8u * i));
    write_exact(b, 8);
}
static void put32(uint32_t v) {
    uint8_t b[4]; for (unsigned i = 0; i < 4; ++i) b[i] = (uint8_t)(v >> (8u * i));
    write_exact(b, 4);
}
static size_t extent(uint64_t value) {
    if (value > LIMIT) fail();
    return (size_t)value;
}
static size_t offset(const uint8_t *base, uint64_t residue) {
    if (residue > 7) fail();
    return 16u + (((size_t)residue + 8u - ((uintptr_t)base & 7u)) & 7u);
}
static int equal_outside(const uint8_t *before, const uint8_t *after,
                         size_t start, size_t end, size_t size) {
    return !memcmp(before, after, start) && !memcmp(before + end, after + end, size - end);
}
int main(void) {
    uint8_t magic[8]; read_exact(magic, 8);
    if (sizeof(size_t) != 8 || memcmp(magic, "EXABI001", 8)) fail();
    uint64_t count = word(); if (!count || count > 16384) fail();
    size_t maxima[3], sizes[3];
    uint8_t *buffers[3], *before[3];
    for (unsigned i = 0; i < 3; ++i) {
        maxima[i] = extent(word()); sizes[i] = maxima[i] + GUARD;
        buffers[i] = (uint8_t *)malloc(sizes[i]); before[i] = (uint8_t *)malloc(sizes[i]);
        if (!buffers[i] || !before[i]) fail();
    }
    write_exact("EXRES001", 8); put64(count);
    for (uint64_t row = 0; row < count; ++row) {
        size_t lengths[3], starts[3]; uint64_t residues[3];
        for (unsigned i = 0; i < 3; ++i) {
            lengths[i] = extent(word()); if (lengths[i] > maxima[i]) fail();
        }
        size_t used = extent(word()); if (used > lengths[2]) used = lengths[2];
        for (unsigned i = 0; i < 3; ++i) {
            residues[i] = word(); starts[i] = offset(buffers[i], residues[i]);
        }
        memset(buffers[0], 0x69, sizes[0]);
        memset(buffers[1], 0xa7, sizes[1]);
        memset(buffers[2], 0xc4, sizes[2]);
        read_exact(buffers[0] + starts[0], lengths[0]);
        for (unsigned i = 0; i < 3; ++i) memcpy(before[i], buffers[i], sizes[i]);
        uint32_t status = trnm_executor_profile_aarch64_hia_v1(
            buffers[0] + starts[0], lengths[0], buffers[1] + starts[1], lengths[1],
            buffers[2] + starts[2], lengths[2]);
        uint32_t flags = (uint32_t)!memcmp(before[0], buffers[0], sizes[0]);
        flags |= (uint32_t)equal_outside(before[1], buffers[1], starts[1], starts[1] + lengths[1], sizes[1]) << 1;
        flags |= (uint32_t)equal_outside(before[2], buffers[2], starts[2], starts[2] + lengths[2], sizes[2]) << 2;
        flags |= (uint32_t)equal_outside(before[2], buffers[2], starts[2], starts[2] + used, sizes[2]) << 3;
        flags |= (uint32_t)!memcmp(before[2], buffers[2], sizes[2]) << 4;
        for (unsigned i = 0; i < 3; ++i)
            flags |= (uint32_t)(((uintptr_t)(buffers[i] + starts[i]) & 7u) == residues[i]) << (5u + i);
        put32(status); put32(flags); put64(lengths[1]);
        for (unsigned i = 0; i < 3; ++i) put64((uint64_t)(uintptr_t)(buffers[i] + starts[i]));
        write_exact(buffers[1] + starts[1], lengths[1]);
    }
    if (fgetc(stdin) != EOF || fflush(stdout)) fail();
    for (unsigned i = 0; i < 3; ++i) { free(buffers[i]); free(before[i]); }
    return 0;
}
