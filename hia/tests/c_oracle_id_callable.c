#define _GNU_SOURCE
#include "../platform/oracle_id_callable_v1/oracle_id.h"
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

static _Atomic unsigned long calls;

static void require(int condition, const char *message) {
    if (!condition) {
        fprintf(stderr, "Oracle ID ABI check failed: %s\n", message);
        exit(1);
    }
}

static void *allocate(size_t length) {
    void *result = malloc(length == 0 ? 1 : length);
    require(result != NULL, "allocation");
    return result;
}

static int filled(const unsigned char *bytes, size_t length, unsigned char value) {
    for (size_t i = 0; i < length; ++i)
        if (bytes[i] != value) return 0;
    return 1;
}

static uint64_t word(const unsigned char *bytes) {
    uint64_t value = 0;
    for (unsigned i = 0; i < 8; ++i) value |= (uint64_t)bytes[i] << (i * 8);
    return value;
}

static uint32_t invoke(const unsigned char *input, size_t input_length,
                       unsigned char *output, size_t output_length,
                       unsigned char *workspace, size_t workspace_length) {
    atomic_fetch_add_explicit(&calls, 1, memory_order_relaxed);
    return trnm_oracle_id_hia_v1(input, input_length, output, output_length,
                               workspace, workspace_length);
}

static void exercise(const unsigned char *raw, size_t length, uint32_t expected,
                     const unsigned char *canonical, size_t canonical_length) {
    size_t output_capacity = 8 + canonical_length;
    size_t workspace_capacity = 512 + 2 * length;
    unsigned char *input = allocate(length + 32);
    unsigned char *output = allocate(output_capacity + 32);
    unsigned char *workspace = allocate(workspace_capacity + 32);
    memset(input, 0x39, length + 32);
    memcpy(input + 16, raw, length);
    memset(output, 0xa5, output_capacity + 32);
    memset(workspace, 0x6c, workspace_capacity + 32);
    uint32_t status = invoke(input + 16, length, output + 16, output_capacity,
                             workspace + 16, workspace_capacity);
    if (status != expected) {
        fprintf(stderr, "Oracle ID expected code %u, got %u at length %zu\n",
                expected, status, length);
        exit(1);
    }
    require(word(output + 16) == canonical_length, "canonical frame length");
    require(memcmp(output + 24, canonical, canonical_length) == 0, "canonical frame bytes");
    require(filled(output, 16, 0xa5) &&
            filled(output + 16 + output_capacity, 16, 0xa5), "output redzones");
    require(filled(workspace, 16, 0x6c) &&
            filled(workspace + 16 + workspace_capacity, 16, 0x6c), "workspace redzones");
    require(filled(input, 16, 0x39) && filled(input + 16 + length, 16, 0x39) &&
            memcmp(input + 16, raw, length) == 0, "input preservation");
    free(input);
    free(output);
    free(workspace);
}

static void literal(const char *raw, uint32_t code, const char *canonical) {
    exercise((const unsigned char *)raw, strlen(raw), code,
             (const unsigned char *)canonical, strlen(canonical));
}

static void examples(void) {
    literal("", 1, "");
    literal("venue.main-9", 0, "venue.main-9");
    literal(" ALPHA ", 2, "alpha");
    literal("\t\r\n ", 1, "");
    literal("\342\200\203" "ALPHA" "\302\240", 2, "alpha");
    literal("\302\205", 1, "");
    literal("\303\204", 0, "\303\204");
    literal("a\342\200\213b", 0, "a\342\200\213b");
    literal("\357\273\277", 0, "\357\273\277");
    literal("a\342\200\203b", 2, "a\342\200\203b");
    literal("ab\177cd", 2, "ab\177cd");
    literal("\001Ab\002", 2, "\001ab\002");
    const unsigned char embedded[] = {'a', 0, 'b'};
    exercise(embedded, sizeof embedded, 2, embedded, sizeof embedded);
}

static void malformed(void) {
    static const struct { unsigned char bytes[5]; size_t length; } invalid[] = {
        {{0x80},1}, {{0xbf},1}, {{0xc0,0x80},2}, {{0xc1,0xbf},2},
        {{0xc2},1}, {{0xdf,0x41},2}, {{0xe0,0x80,0x80},3},
        {{0xe2,0x82},2}, {{0xed,0xa0,0x80},3}, {{0xef,0xbf},2},
        {{0xf0,0x80,0x80,0x80},4}, {{0xf0,0x90,0x80},3},
        {{0xf4,0x90,0x80,0x80},4}, {{0xf5,0x80,0x80,0x80},4},
        {{0xfe},1}, {{0xff},1}, {{'a',0xe2,0x82,'b'},4}
    };
    for (size_t i = 0; i < sizeof invalid / sizeof invalid[0]; ++i) {
        unsigned char output[64], workspace[1024];
        memset(output, 0xa5, sizeof output);
        memset(workspace, 0x6c, sizeof workspace);
        unsigned char input[5];
        memcpy(input, invalid[i].bytes, sizeof input);
        require(invoke(input, invalid[i].length, output, sizeof output,
                       workspace, sizeof workspace) == 100, "invalid UTF-8 refusal");
        require(filled(output, sizeof output, 0xa5) &&
                filled(workspace, sizeof workspace, 0x6c), "UTF-8 refusal preserves mutable spans");
        require(memcmp(input, invalid[i].bytes, sizeof input) == 0, "invalid input preservation");
    }
}

static void capacities(void) {
    static const unsigned char raw[] = " AbC ";
    const size_t length = sizeof raw - 1;
    const size_t required = 512 + 2 * length;
    unsigned char output[64], workspace[1024];
    for (size_t capacity = 0; capacity < 11; ++capacity) {
        memset(output, 0xa5, sizeof output);
        memset(workspace, 0x6c, sizeof workspace);
        require(invoke(raw, length, output, capacity, workspace, required) == 102,
                "short output refusal");
        require(filled(output, sizeof output, 0xa5), "short output has no partial frame");
        require(filled(workspace + required, sizeof workspace - required, 0x6c),
                "short output workspace bound");
    }
    const size_t short_lengths[] = {0, 1, 511, 512, required - 1};
    for (size_t i = 0; i < sizeof short_lengths / sizeof short_lengths[0]; ++i) {
        memset(output, 0xa5, sizeof output);
        memset(workspace, 0x6c, sizeof workspace);
        require(invoke(raw, length, output, sizeof output,
                       workspace, short_lengths[i]) == 101, "short workspace refusal");
        require(filled(output, sizeof output, 0xa5) &&
                filled(workspace, sizeof workspace, 0x6c), "workspace refusal has no writes");
    }
    memset(output, 0xa5, sizeof output);
    memset(workspace, 0x6c, sizeof workspace);
    require(invoke((const unsigned char *)"", 0, output, 7, workspace, 512) == 102,
            "empty frame still requires eight bytes");
    require(filled(output, sizeof output, 0xa5), "empty refusal has no partial frame");
    const unsigned char invalid[] = {0xff};
    memset(output, 0xa5, sizeof output);
    memset(workspace, 0x6c, sizeof workspace);
    require(invoke(invalid, 1, output, 0, workspace, 513) == 101,
            "workspace refusal precedes UTF-8 validation");
    require(filled(output, sizeof output, 0xa5) &&
            filled(workspace, sizeof workspace, 0x6c), "precedence preserves spans");
}

struct guarded {
    unsigned char *mapping;
    size_t mapping_length;
    unsigned char *bytes;
    unsigned char *usable;
    size_t usable_length;
};

static struct guarded guard(size_t length) {
    long page_value = sysconf(_SC_PAGESIZE);
    require(page_value > 0, "page size");
    size_t page = (size_t)page_value;
    size_t usable = ((length + page - 1) / page) * page;
    if (usable == 0) usable = page;
    size_t total = usable + 2 * page;
    unsigned char *mapping = mmap(NULL, total, PROT_READ | PROT_WRITE,
                                  MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    require(mapping != MAP_FAILED, "guard mapping");
    require(mprotect(mapping, page, PROT_NONE) == 0 &&
            mprotect(mapping + page + usable, page, PROT_NONE) == 0, "guard pages");
    struct guarded result = {mapping, total, mapping + page + usable - length,
                             mapping + page, usable};
    return result;
}

static void guard_pages(void) {
    const size_t lengths[] = {1, 3, 17, 31, 511, 1023, 4096, 4097};
    for (size_t i = 0; i < sizeof lengths / sizeof lengths[0]; ++i) {
        size_t length = lengths[i];
        struct guarded input = guard(length);
        struct guarded output = guard(8 + length);
        struct guarded workspace = guard(512 + 2 * length);
        memset(input.bytes, 'v', length);
        memset(output.usable, 0xa5, output.usable_length);
        memset(workspace.usable, 0x6c, workspace.usable_length);
        require(mprotect(input.usable, input.usable_length, PROT_READ) == 0, "read-only input");
        require(invoke(input.bytes, length, output.bytes, 8 + length,
                       workspace.bytes, 512 + 2 * length) == 0, "guarded call");
        require(word(output.bytes) == length && filled(output.bytes + 8, length, 'v'),
                "guarded canonical frame");
        require(filled(output.usable, (size_t)(output.bytes - output.usable), 0xa5),
                "output prefix preserved");
        require(filled(workspace.usable, (size_t)(workspace.bytes - workspace.usable), 0x6c),
                "workspace prefix preserved");
        require(munmap(input.mapping, input.mapping_length) == 0 &&
                munmap(output.mapping, output.mapping_length) == 0 &&
                munmap(workspace.mapping, workspace.mapping_length) == 0, "guard cleanup");
    }
}

static void large_strings(void) {
    const size_t length = (1U << 20) + 73;
    unsigned char *raw = allocate(length), *canonical = allocate(length);
    memset(raw, 'v', length);
    memset(canonical, 'v', length);
    exercise(raw, length, 0, canonical, length);
    raw[0] = 'V';
    raw[length - 1] = 'V';
    exercise(raw, length, 2, canonical, length);
    raw[0] = ' ';
    raw[length - 1] = '\t';
    exercise(raw, length, 2, canonical, length - 2);
    free(raw);
    free(canonical);
}

static void *thread_main(void *argument) {
    (void)argument;
    for (unsigned i = 0; i < 100; ++i) {
        literal("parallel-id", 0, "parallel-id");
        literal(" Parallel-ID ", 2, "parallel-id");
        literal("\342\200\203", 1, "");
    }
    return NULL;
}

static void reentrant(void) {
    pthread_t threads[6];
    for (size_t i = 0; i < 6; ++i)
        require(pthread_create(&threads[i], NULL, thread_main, NULL) == 0, "thread create");
    for (size_t i = 0; i < 6; ++i)
        require(pthread_join(threads[i], NULL) == 0, "thread join");
}

int main(int argc, char **argv) {
    require(sizeof(size_t) == 8, "64-bit ABI");
    require(argc == 2, "one test group required");
    if (strcmp(argv[1], "examples") == 0) examples();
    else if (strcmp(argv[1], "malformed") == 0) malformed();
    else if (strcmp(argv[1], "capacities") == 0) capacities();
    else if (strcmp(argv[1], "guard-pages") == 0) guard_pages();
    else if (strcmp(argv[1], "large-strings") == 0) large_strings();
    else if (strcmp(argv[1], "reentrant") == 0) reentrant();
    else require(0, "unknown group");
    printf("{\"group\":\"%s\",\"native_calls\":%lu,\"status\":\"PASS\"}\n",
           argv[1], atomic_load_explicit(&calls, memory_order_relaxed));
    return 0;
}
