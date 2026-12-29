#define _GNU_SOURCE 1
#include "worker_proc_children.h"
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

#ifdef TRNM_PROC_CHILDREN_FAULT_PROVIDER
/* Qualification-only object: never placed in the product archive. */
uint32_t trnm_worker_proc_children_hia_v1(
    const unsigned char *input, size_t input_length,
    unsigned char *output, size_t output_length,
    unsigned char *scratch, size_t scratch_length) {
    unsigned mode = input_length ? input[0] : 0;
    if (mode == 0x80) return 1234;
    if (mode == 0x81 && output_length) { output[0] ^= 1; return 5; }
    if (mode == 0x82 && scratch_length) { scratch[0] ^= 1; return 5; }
    if (mode == 0x83 && output_length >= 8) { memset(output, 0xff, 8); return 0; }
    if ((mode == 0x84 || mode == 0x85) && output_length >= 16) {
        memset(output, 0, 16);
        output[0] = 2;
        output[8] = mode == 0x84 ? 2 : 1;
        output[12] = 1;
        return 0;
    }
    if (mode >= 0x86 && mode <= 0x88 && output_length >= 8) {
        memset(output, 0, 8);
        if (mode == 0x86) output[8] ^= 1;
        if (mode == 0x87) scratch[scratch_length] ^= 1;
        if (mode == 0x88) output[output_length] ^= 1;
        return 0;
    }
    return 1; /* Deliberately inconsistent UTF-8 refusal for valid ASCII. */
}
#else

static const unsigned char valid[] = "4294967295 10000 3 0 +3 0000 9999";
enum { OUTPUT_NEEDED = 36, SCRATCH_NEEDED = 1258, OUTPUT_USED = 28 };

static void checked(int condition) { if (!condition) abort(); }

static uint32_t word(const unsigned char *p) {
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static int expected(const unsigned char *output) {
    return word(output) == 5 && word(output + 4) == 0 && word(output + 8) == 0
        && word(output + 12) == 3 && word(output + 16) == 9999
        && word(output + 20) == 10000 && word(output + 24) == UINT32_MAX;
}

static void *repeated(void *unused) {
    (void)unused;
    for (unsigned i = 0; i < 256; ++i) {
        unsigned char output[OUTPUT_NEEDED + 17], scratch[SCRATCH_NEEDED + 19];
        memset(output, 0xa5, sizeof(output));
        memset(scratch, 0x6c, sizeof(scratch));
        checked(trnm_worker_proc_children_hia_v1(valid, sizeof(valid) - 1,
            output, OUTPUT_NEEDED, scratch, SCRATCH_NEEDED) == 0);
        checked(expected(output));
        for (size_t j = OUTPUT_USED; j < sizeof(output); ++j) checked(output[j] == 0xa5);
        for (size_t j = SCRATCH_NEEDED; j < sizeof(scratch); ++j) checked(scratch[j] == 0x6c);
        memset(output, 0xa5, sizeof(output));
        memset(scratch, 0x6c, sizeof(scratch));
        checked(trnm_worker_proc_children_hia_v1((const unsigned char *)"x", 1,
            output, OUTPUT_NEEDED, scratch, SCRATCH_NEEDED) == 5);
        for (size_t j = 0; j < sizeof(output); ++j) checked(output[j] == 0xa5);
        for (size_t j = 0; j < sizeof(scratch); ++j) checked(scratch[j] == 0x6c);
    }
    return NULL;
}

static int guarded(void) {
    long page_long = sysconf(_SC_PAGESIZE);
    checked(page_long > SCRATCH_NEEDED && (size_t)page_long > sizeof(valid));
    size_t page = (size_t)page_long;
    unsigned char *in = mmap(NULL, page * 2, PROT_READ | PROT_WRITE,
        MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    unsigned char *out = mmap(NULL, page * 2, PROT_READ | PROT_WRITE,
        MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    unsigned char *work = mmap(NULL, page * 2, PROT_READ | PROT_WRITE,
        MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    checked(in != MAP_FAILED && out != MAP_FAILED && work != MAP_FAILED);
    unsigned char *record = in + page - (sizeof(valid) - 1);
    memcpy(record, valid, sizeof(valid) - 1);
    memset(out, 0xa5, page);
    memset(work, 0x6c, page);
    checked(mprotect(in, page, PROT_READ) == 0);
    checked(mprotect(in + page, page, PROT_NONE) == 0);
    checked(mprotect(out + page, page, PROT_NONE) == 0);
    checked(mprotect(work + page, page, PROT_NONE) == 0);
    checked(trnm_worker_proc_children_hia_v1(record, sizeof(valid) - 1,
        out + page - OUTPUT_NEEDED, OUTPUT_NEEDED,
        work + page - SCRATCH_NEEDED, SCRATCH_NEEDED) == 0);
    checked(expected(out + page - OUTPUT_NEEDED));
    for (size_t j = 0; j < page - OUTPUT_NEEDED; ++j) checked(out[j] == 0xa5);
    for (size_t j = page - OUTPUT_NEEDED + OUTPUT_USED; j < page; ++j) checked(out[j] == 0xa5);
    for (size_t j = 0; j < page - SCRATCH_NEEDED; ++j) checked(work[j] == 0x6c);
    memset(out, 0xa5, page);
    checked(trnm_worker_proc_children_hia_v1(record, sizeof(valid) - 1,
        out + page, 0, work + page, 0) == 102);
    checked(trnm_worker_proc_children_hia_v1(record, sizeof(valid) - 1,
        out + page - OUTPUT_NEEDED, OUTPUT_NEEDED, work + page, 0) == 103);
    for (size_t j = 0; j < page; ++j) checked(out[j] == 0xa5);
    checked(munmap(in, page * 2) == 0 && munmap(out, page * 2) == 0
        && munmap(work, page * 2) == 0);
    pthread_t threads[4];
    for (unsigned i = 0; i < 4; ++i) checked(pthread_create(&threads[i], NULL, repeated, NULL) == 0);
    for (unsigned i = 0; i < 4; ++i) checked(pthread_join(threads[i], NULL) == 0);
    puts("guard-pages:pass reentrant-calls:2048");
    return 0;
}

static void write_word(uint32_t value) {
    unsigned char raw[4] = {(unsigned char)value, (unsigned char)(value >> 8),
        (unsigned char)(value >> 16), (unsigned char)(value >> 24)};
    checked(fwrite(raw, 1, sizeof(raw), stdout) == sizeof(raw));
}

static int batch(void) {
    for (;;) {
        unsigned char header[12];
        size_t n = fread(header, 1, sizeof(header), stdin);
        if (!n && feof(stdin)) return 0;
        checked(n == sizeof(header));
        uint32_t length = word(header), capacity = word(header + 4), work = word(header + 8);
        checked(length <= 1048577 && capacity <= 1048608 && work <= 1048608);
        unsigned char *input = malloc((size_t)length + 1);
        unsigned char *copy = malloc((size_t)length + 1);
        unsigned char *output = malloc((size_t)capacity + 16);
        unsigned char *scratch = malloc((size_t)work + 16);
        checked(input && copy && output && scratch);
        checked(fread(input, 1, length, stdin) == length);
        memcpy(copy, input, length);
        memset(output, 0xa5, (size_t)capacity + 16);
        memset(scratch, 0x6c, (size_t)work + 16);
        uint32_t result = trnm_worker_proc_children_hia_v1(input, length,
            output + 8, capacity, scratch + 8, work);
        checked(memcmp(input, copy, length) == 0);
        for (size_t j = 0; j < 8; ++j) checked(output[j] == 0xa5 && scratch[j] == 0x6c);
        for (size_t j = (size_t)capacity + 8; j < (size_t)capacity + 16; ++j) checked(output[j] == 0xa5);
        for (size_t j = (size_t)work + 8; j < (size_t)work + 16; ++j) checked(scratch[j] == 0x6c);
        write_word(result);
        checked(fwrite(output + 8, 1, capacity, stdout) == capacity);
        checked(fwrite(scratch + 8, 1, work, stdout) == work);
        free(scratch);
        free(output);
        free(copy);
        free(input);
    }
}

int main(int argc, char **argv) {
    checked(argc == 2);
    if (!strcmp(argv[1], "guard")) return guarded();
    checked(!strcmp(argv[1], "batch"));
    return batch();
}
#endif
