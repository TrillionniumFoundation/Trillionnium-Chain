#include "worker_proc_children.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern uint64_t trnm_worker_proc_children_borrowed_aarch64_v1(
    const unsigned char *, size_t, unsigned char *, size_t,
    unsigned char *, size_t);

static void check(int ok) { if (!ok) abort(); }

static void unchanged(const unsigned char *p, size_t n, unsigned char value) {
    for (size_t i = 0; i < n; ++i) check(p[i] == value);
}

int main(void) {
    unsigned char output[64], scratch[2048];
    memset(output, 0xa5, sizeof output);
    memset(scratch, 0x6c, sizeof scratch);
    uint64_t packed = trnm_worker_proc_children_borrowed_aarch64_v1(
        NULL, 1, output, sizeof output, scratch, sizeof scratch);
    check((packed >> 32) != 0 && (uint32_t)packed == 0);
    check(trnm_worker_proc_children_hia_v1(
        NULL, 1, output, sizeof output, scratch, sizeof scratch) == 255);
    unchanged(output, sizeof output, 0xa5);
    unchanged(scratch, sizeof scratch, 0x6c);
    packed = trnm_worker_proc_children_borrowed_aarch64_v1(
        output, 1, output, sizeof output, scratch, sizeof scratch);
    check((packed >> 32) != 0 && (uint32_t)packed == 0);
    check(trnm_worker_proc_children_hia_v1(
        output, 1, output, sizeof output, scratch, sizeof scratch) == 255);
    unchanged(output, sizeof output, 0xa5);
    unchanged(scratch, sizeof scratch, 0x6c);
    packed = trnm_worker_proc_children_borrowed_aarch64_v1(
        NULL, 1048577, output, sizeof output, scratch, sizeof scratch);
    check((packed >> 32) != 0 && (uint32_t)packed == 0);
    check(trnm_worker_proc_children_hia_v1(
        NULL, 1048577, output, sizeof output, scratch, sizeof scratch) == 100);
    unchanged(output, sizeof output, 0xa5);
    unchanged(scratch, sizeof scratch, 0x6c);
    puts("packed-refusal:pass u32-mapping:pass input-limit:pass");
    return 0;
}
