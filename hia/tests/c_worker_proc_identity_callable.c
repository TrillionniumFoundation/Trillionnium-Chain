#define _GNU_SOURCE 1
#include "worker_proc_identity.h"
#include <errno.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

#ifdef TRNM_PROC_IDENTITY_FAULT_PROVIDER
/* This separately compiled negative-test object is never a product member. */
uint32_t trnm_worker_proc_identity_hia_v1(
    const unsigned char *input, size_t input_length,
    unsigned char *output, size_t output_length,
    unsigned char *scratch, size_t scratch_length) {
    if (input_length && input[0] == 0x81 && output_length) {
        output[0] ^= 1;
        return 2;
    }
    if (input_length && input[0] == 0x82 && scratch_length) {
        scratch[0] ^= 1;
        return 0;
    }
    if (input_length && input[0] == 0x80) return 1234;
    return 1; /* Deliberately inconsistent UTF-8 refusal for valid ASCII. */
}
#else

static const unsigned char valid[] =
    "29 (command with ) spaces) Z 17 29 "
    "0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 987654321\n";

static uint32_t word(const unsigned char *p) {
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static int expected(const unsigned char *output) {
    return word(output) == 29 && word(output + 4) == 17 && word(output + 8) == 29
        && word(output + 12) == UINT32_C(987654321) && word(output + 16) == 0;
}

static void checked(int condition) {
    if (!condition) abort();
}

static void *repeated(void *unused) {
    (void)unused;
    for (unsigned i = 0; i < 1024; ++i) {
        unsigned char output[37], scratch[19];
        memset(output, 0xa5, sizeof(output));
        memset(scratch, 0x6c, sizeof(scratch));
        checked(trnm_worker_proc_identity_hia_v1(valid, sizeof(valid) - 1,
            output, sizeof(output), scratch, sizeof(scratch)) == 0);
        checked(expected(output));
        for (size_t j = 20; j < sizeof(output); ++j) checked(output[j] == 0xa5);
        for (size_t j = 0; j < sizeof(scratch); ++j) checked(scratch[j] == 0x6c);
        memset(output, 0xa5, sizeof(output));
        checked(trnm_worker_proc_identity_hia_v1((const unsigned char *)"", 0,
            output, sizeof(output), scratch, sizeof(scratch)) == 2);
        for (size_t j = 0; j < sizeof(output); ++j) checked(output[j] == 0xa5);
    }
    return NULL;
}

static int guarded(void) {
    long page_long = sysconf(_SC_PAGESIZE);
    checked(page_long > 0 && (size_t)page_long > sizeof(valid));
    size_t page = (size_t)page_long;
    unsigned char *in = mmap(NULL, page * 2, PROT_READ | PROT_WRITE,
        MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    unsigned char *out = mmap(NULL, page * 2, PROT_READ | PROT_WRITE,
        MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    checked(in != MAP_FAILED && out != MAP_FAILED);
    unsigned char *record = in + page - (sizeof(valid) - 1);
    memcpy(record, valid, sizeof(valid) - 1);
    memset(out, 0xa5, page);
    checked(mprotect(in, page, PROT_READ) == 0);
    checked(mprotect(in + page, page, PROT_NONE) == 0);
    checked(mprotect(out + page, page, PROT_NONE) == 0);
    unsigned char scratch[19];
    memset(scratch, 0x6c, sizeof(scratch));
    checked(trnm_worker_proc_identity_hia_v1(record, sizeof(valid) - 1,
        out + page - 20, 20, scratch, sizeof(scratch)) == 0);
    checked(expected(out + page - 20));
    for (size_t j = 0; j < page - 20; ++j) checked(out[j] == 0xa5);
    for (size_t j = 0; j < sizeof(scratch); ++j) checked(scratch[j] == 0x6c);
    checked(trnm_worker_proc_identity_hia_v1(record, sizeof(valid) - 1,
        out + page, 0, scratch, sizeof(scratch)) == 102);
    checked(munmap(in, page * 2) == 0 && munmap(out, page * 2) == 0);
    pthread_t threads[4];
    for (unsigned i = 0; i < 4; ++i) checked(pthread_create(&threads[i], NULL, repeated, NULL) == 0);
    for (unsigned i = 0; i < 4; ++i) checked(pthread_join(threads[i], NULL) == 0);
    puts("guard-pages:pass reentrant-calls:8192");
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
        checked(length <= 1048577 && capacity <= 64 && work <= 64);
        unsigned char *input = malloc((size_t)length + 1);
        unsigned char *copy = malloc((size_t)length + 1);
        checked(input && copy);
        checked(fread(input, 1, length, stdin) == length);
        memcpy(copy, input, length);
        unsigned char output[80], scratch[80];
        memset(output, 0xa5, sizeof(output));
        memset(scratch, 0x6c, sizeof(scratch));
        uint32_t result = trnm_worker_proc_identity_hia_v1(input, length,
            output + 8, capacity, scratch + 8, work);
        checked(memcmp(input, copy, length) == 0);
        for (size_t j = 0; j < 8; ++j) checked(output[j] == 0xa5 && scratch[j] == 0x6c);
        for (size_t j = 8 + capacity; j < sizeof(output); ++j) checked(output[j] == 0xa5);
        for (size_t j = 8 + work; j < sizeof(scratch); ++j) checked(scratch[j] == 0x6c);
        write_word(result);
        checked(fwrite(output + 8, 1, capacity, stdout) == capacity);
        checked(fwrite(scratch + 8, 1, work, stdout) == work);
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
