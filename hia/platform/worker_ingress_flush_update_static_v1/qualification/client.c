#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef __cplusplus
extern "C" {
#endif
uint64_t f0(const uint8_t *, size_t, uint8_t *, size_t, uint8_t *, size_t);
uint64_t trnm_worker_ingress_flush_update_hia_v1(
    const uint8_t *, size_t, uint8_t *, size_t, uint8_t *, size_t);
#ifdef __cplusplus
}
#endif

static size_t paired_calls;

static void check(int ok, const char *message) {
    if (!ok) { fprintf(stderr, "%s\n", message); exit(2); }
}

static uint64_t word(const uint8_t *raw) {
    uint64_t value = 0;
    for (size_t at = 0; at < 8; ++at) value |= (uint64_t)raw[at] << (8 * at);
    return value;
}

static uint8_t *allocate(size_t size, uint8_t fill) {
    uint8_t *raw = (uint8_t *)malloc(size);
    check(raw != NULL, "ordinary caller allocation failed");
    memset(raw, fill, size);
    return raw;
}

static void filled(const uint8_t *raw, size_t size, uint8_t value, const char *message) {
    for (size_t at = 0; at < size; ++at) check(raw[at] == value, message);
}

static void take(FILE *input, uint8_t *raw, size_t size) {
    check(fread(raw, 1, size, input) == size, "incomplete ordinary fixture");
}

static uint64_t read_word(FILE *input) {
    uint8_t raw[8];
    take(input, raw, sizeof raw);
    return word(raw);
}

struct observation { uint64_t kind; size_t required; };

static struct observation pair(const uint8_t *request, size_t bytes, size_t capacity,
                               size_t workspace, uint64_t records, uint64_t matching,
                               uint64_t target, uint64_t expected_kind, size_t expected_required) {
    check(bytes <= (4U << 20) && capacity <= (8U << 20) && workspace <= 257,
          "ordinary fixture exceeds explicit client bounds");
    uint8_t *input = allocate(bytes + 17, 0x91);
    uint8_t *saved = allocate(bytes + 17, 0x91);
    memcpy(input, request, bytes);
    memcpy(saved, input, bytes + 17);
    uint8_t *old_output = allocate(capacity + 17, 0x3d);
    uint8_t *new_output = allocate(capacity + 17, 0x3d);
    uint8_t old_work[274], new_work[274];
    memset(old_work, 0xa7, sizeof old_work);
    memset(new_work, 0xa7, sizeof new_work);
    uint64_t old_status = f0(input, bytes, old_output, capacity, old_work, workspace);
    check(memcmp(input, saved, bytes + 17) == 0, "reference changed immutable request");
    uint64_t new_status = trnm_worker_ingress_flush_update_hia_v1(
        input, bytes, new_output, capacity, new_work, workspace);
    check(memcmp(input, saved, bytes + 17) == 0, "composed entry changed immutable request");
    check(old_status == new_status && old_status <= UINT32_MAX,
          "whole foreign status differs from unchanged original");
    check(memcmp(old_output, new_output, capacity + 17) == 0,
          "complete output or unused suffix differs from original");
    check(memcmp(old_work, new_work, sizeof old_work) == 0,
          "complete metadata or workspace suffix differs from original");
    filled(new_output + capacity, 17, 0x3d, "output extent guard changed");
    filled(new_work + workspace, sizeof new_work - workspace, 0xa7, "workspace extent guard changed");
    struct observation result = {expected_kind, expected_required};
    if (workspace < 256) {
        check(old_status == 103, "original short workspace status differs");
        filled(new_output, capacity + 17, 0x3d, "short workspace published output");
        filled(new_work, sizeof new_work, 0xa7, "short workspace published metadata");
    } else {
        check(memcmp(new_work, "WJIGFR01", 8) == 0 && word(new_work + 8) < 4,
              "original result kind or magic differs");
        result.kind = word(new_work + 8);
        result.required = (size_t)word(new_work + 32);
        check(word(new_work + 16) == records && word(new_work + 24) == matching
              && word(new_work + 56) == target, "complete original metadata differs");
        if (expected_kind != UINT64_MAX)
            check(result.kind == expected_kind && result.required == expected_required,
                  "repeated operation changed its own original measurement");
        if (result.kind == 1) {
            check(old_status == 1 && result.required == 0, "original no-match result differs");
            filled(new_output, capacity + 17, 0x3d, "no-match published output");
        } else if (capacity < result.required) {
            check(old_status == 102, "original short output result differs");
            filled(new_output, capacity + 17, 0x3d, "short output published partial data");
        } else {
            check(old_status == result.kind, "complete original result status differs");
            filled(new_output + result.required, capacity + 17 - result.required,
                   0x3d, "unused output bytes changed");
        }
    }
    ++paired_calls;
    free(new_output); free(old_output); free(saved); free(input);
    return result;
}

int main(int argc, char **argv) {
    check(argc == 2, "one fixture file is required");
    FILE *input = fopen(argv[1], "rb");
    check(input != NULL, "fixture open failed");
    uint8_t magic[8];
    take(input, magic, sizeof magic);
    check(memcmp(magic, "WIGTEST1", 8) == 0, "fixture header differs");
    uint64_t count = read_word(input), kinds[4] = {0, 0, 0, 0};
    check(count > 0 && count < 1024, "fixture roster is invalid");
    for (uint64_t index = 0; index < count; ++index) {
        uint64_t extent = read_word(input), records = read_word(input);
        uint64_t matching = read_word(input), target = read_word(input);
        check(extent > 0 && extent < (4U << 20), "fixture request length differs");
        size_t bytes = (size_t)extent;
        uint8_t *request = allocate(bytes, 0);
        take(input, request, bytes);
        struct observation first = pair(request, bytes, bytes + 65536, 256,
                                         records, matching, target, UINT64_MAX, 0);
        check(first.kind < 4 && first.required <= bytes + 65536, "complete request result is invalid");
        ++kinds[first.kind];
        (void)pair(request, bytes, first.required, 256, records, matching, target,
                   first.kind, first.required);
        (void)pair(request, bytes, 0, 256, records, matching, target, first.kind, first.required);
        if (first.required)
            (void)pair(request, bytes, first.required - 1, 256, records, matching, target,
                       first.kind, first.required);
        (void)pair(request, bytes, first.required, 255, records, matching, target,
                   first.kind, first.required);
        (void)pair(request, bytes, first.required, 0, records, matching, target,
                   first.kind, first.required);
        (void)pair(request, bytes, first.required, 257, records, matching, target,
                   first.kind, first.required);
        free(request);
    }
    check(fgetc(input) == EOF && !ferror(input) && fclose(input) == 0, "fixture trailing data or read error");
    for (size_t index = 0; index < 4; ++index) check(kinds[index] > 0, "result kind was not exercised");
    printf("{\"status\":\"PASS\",\"ordinary_cases\":%" PRIu64
           ",\"paired_calls\":%zu,\"result_kinds\":[%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%" PRIu64
           "],\"complete_buffers\":true,\"input_preserved\":true,\"runtime_observer\":false}\n",
           count, paired_calls, kinds[0], kinds[1], kinds[2], kinds[3]);
    return 0;
}
