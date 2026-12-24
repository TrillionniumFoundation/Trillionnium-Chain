#define _POSIX_C_SOURCE 200809L
#include "worker_journal_next_task.h"
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#if !defined(__linux__) || !defined(__x86_64__)
#error This consumer requires the admitted Linux x86-64 ABI.
#endif
#ifdef __cplusplus
#define CHECK_SIZE(x) static_assert((x), #x)
#else
#define CHECK_SIZE(x) _Static_assert((x), #x)
#endif
CHECK_SIZE(sizeof(trnm_worker_journal_task_result) == 80);
CHECK_SIZE(offsetof(trnm_worker_journal_task_result, value) == 8);
CHECK_SIZE(offsetof(trnm_worker_journal_task_result, token_end) == 72);
typedef uint64_t (*next_fn)(const uint8_t *, uint64_t, trnm_worker_journal_task_result *);
typedef uint64_t (*parse_fn)(const uint8_t *, uint64_t, trnm_worker_journal_task_result *, uint8_t *, uint64_t);
struct guarded_result {
    uint64_t before[2];
    trnm_worker_journal_task_result value;
    uint64_t after[2];
};
static void need(int value, const char *message) {
    if (!value) { fprintf(stderr, "ordinary consumer: %s\n", message); exit(1); }
}
static uint64_t magic(const unsigned char *bytes) {
    uint64_t result = 0; size_t at;
    for (at = 0; at < 8; ++at) result |= (uint64_t)bytes[at] << (8 * at);
    return result;
}
static void guard_result(struct guarded_result *out) { memset(out, 0xa5, sizeof(*out)); }
static void check_guard(const struct guarded_result *out) {
    size_t at;
    for (at = 0; at < 2; ++at) {
        need(out->before[at] == UINT64_C(0xa5a5a5a5a5a5a5a5), "result prefix");
        need(out->after[at] == UINT64_C(0xa5a5a5a5a5a5a5a5), "result suffix");
    }
}
static void emit_result(const char *kind, const char *name, uint64_t status,
                        const trnm_worker_journal_task_result *result) {
    uint64_t words[10]; size_t at;
    memcpy(words, result, sizeof(words));
    printf("%s %s %" PRIu64, kind, name, status);
    /* Six source-observable words; the final four are native-only refinements. */
    for (at = 0; at < 6; ++at) printf(" %" PRIu64, words[at]);
    putchar('\n');
}
static void parse_case(parse_fn function, const char *name, const unsigned char *bytes,
                       size_t length, int success, uint64_t expected) {
    unsigned char *input = (unsigned char *)malloc(length + 32);
    unsigned char *scratch = (unsigned char *)malloc(length + 32);
    struct guarded_result output; uint64_t status; size_t at;
    need(input != NULL && scratch != NULL, "private parser buffers");
    memset(input, 0xa5, length + 32); memset(scratch, 0xa5, length + 32);
    memcpy(input + 16, bytes, length); guard_result(&output);
    status = function(input + 16, (uint64_t)length, &output.value, scratch + 16, (uint64_t)length);
    check_guard(&output);
    need(output.value.magic == magic((const unsigned char *)"WJSTATE1"), "parser magic");
    need(memcmp(input + 16, bytes, length) == 0, "immutable input");
    for (at = 0; at < 16; ++at) {
        need(input[at] == 0xa5 && input[length + 16 + at] == 0xa5, "input extent");
        need(scratch[at] == 0xa5 && scratch[length + 16 + at] == 0xa5, "scratch extent");
    }
    if (success) need(status == 0 && output.value.value == expected, "parser value");
    else need((status >> 32) == 9 && output.value.value == 0, "ordinary JSON refusal");
    emit_result("PARSE", name, status, &output.value);
    free(input); free(scratch);
}
static void put_file(const char *path, const unsigned char *bytes, size_t length) {
    int fd = open(path, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0600); size_t at = 0;
    need(fd >= 0, "create owned fixture");
    while (at < length) {
        ssize_t count = write(fd, bytes + at, length - at);
        if (count < 0 && errno == EINTR) continue;
        need(count > 0, "write owned fixture"); at += (size_t)count;
    }
    need(close(fd) == 0, "close owned fixture");
}
static size_t get_file(const char *path, unsigned char *bytes, size_t capacity) {
    int fd = open(path, O_RDONLY | O_CLOEXEC); size_t at = 0;
    need(fd >= 0, "open resulting state");
    while (at < capacity) {
        ssize_t count = read(fd, bytes + at, capacity - at);
        if (count < 0 && errno == EINTR) continue;
        need(count >= 0, "read resulting state");
        if (count == 0) break;
        at += (size_t)count;
    }
    need(at < capacity, "bounded fixture observation");
    need(close(fd) == 0, "close resulting state"); return at;
}
static void next_case(next_fn function, const char *name, const char *path,
                      int initialize, const unsigned char *initial,
                      size_t initial_length, int success, uint64_t expected) {
    unsigned char before[8193], after[8193];
    size_t before_length = 0, after_length, at;
    struct stat old_stat, new_stat; int had_file = 0;
    struct guarded_result output; uint64_t status;
    if (initialize) put_file(path, initial, initial_length);
    if (stat(path, &old_stat) == 0) {
        had_file = 1; before_length = get_file(path, before, sizeof(before));
    } else need(errno == ENOENT, "ordinary missing state");
    guard_result(&output);
    status = function((const uint8_t *)path, (uint64_t)strlen(path), &output.value);
    check_guard(&output);
    need(output.value.magic == magic((const unsigned char *)"WJNEXT1\0"), "transaction magic");
    need(stat(path, &new_stat) == 0, "resulting state exists");
    need(S_ISREG(new_stat.st_mode) && new_stat.st_nlink == 1, "regular single-link state");
    after_length = get_file(path, after, sizeof(after));
    if (success) {
        char text[96];
        int length = snprintf(text, sizeof(text), "{\n  \"last_task_id\": %" PRIu64 "\n}\n", expected);
        need(status == 0 && output.value.value == expected, "durable identity");
        need(length >= 0 && (size_t)length == after_length &&
             memcmp(after, text, after_length) == 0, "exact durable JSON");
        need((new_stat.st_mode & 0777) == 0600, "private replacement mode");
        if (had_file) need(old_stat.st_ino != new_stat.st_ino, "actual atomic replacement");
    } else {
        need(status != 0 && (status >> 32) != 4 && output.value.value == 0,
             "ordinary transaction refusal");
        need(had_file && before_length == after_length &&
             memcmp(before, after, after_length) == 0, "refusal preserves state");
        need(old_stat.st_ino == new_stat.st_ino, "refusal preserves inode");
    }
    emit_result("NEXT", name, status, &output.value);
    printf("FILE %s ", name);
    for (at = 0; at < after_length; ++at) printf("%02x", (unsigned int)after[at]);
    putchar('\n');
}
int main(int argc, char **argv) {
    void *library, *symbol; next_fn next; parse_fn parse;
    const char *next_name, *parse_name;
    unsigned char padded[8192];
    const unsigned char object[] = "{\"last_task_id\":0}";
    const unsigned char maximum[] = "{\"last_task_id\":18446744073709551615}";
    const unsigned char nested[] =
        "{\"ignored\":[true,null,{\"label\":\"\\uD834\\uDD1E\"}],"
        "\"\\u006cast_task_id\":17}";
    const unsigned char duplicate[] = "{\"last_task_id\":1,\"last_task_id\":2}";
    const unsigned char wrong_type[] = "{\"last_task_id\":\"1\"}";
    CHECK_SIZE(sizeof(next) == sizeof(symbol));
    CHECK_SIZE(sizeof(parse) == sizeof(symbol));
    need(argc == 3, "backend and trusted library arguments");
    need(strcmp(argv[1], "native") == 0 || strcmp(argv[1], "original") == 0, "declared backend");
    next_name = strcmp(argv[1], "native") == 0
        ? "trnm_worker_journal_next_task_id_v1" : "trnm_original_journal_next_task_id_v1";
    parse_name = strcmp(argv[1], "native") == 0
        ? "trnm_worker_state_parse_v1" : "trnm_original_worker_state_parse_v1";
    library = dlopen(argv[2], RTLD_NOW | RTLD_LOCAL);
    need(library != NULL, "load exact retained trusted product");
    symbol = dlsym(library, next_name); need(symbol != NULL, "public next-task entry");
    memcpy(&next, &symbol, sizeof(next));
    symbol = dlsym(library, parse_name); need(symbol != NULL, "public parser entry");
    memcpy(&parse, &symbol, sizeof(parse));
    need(mkdir("inputs", 0700) == 0, "fresh owned fixture directory");
    parse_case(parse, "object", object, sizeof(object) - 1, 1, 0);
    parse_case(parse, "maximum", maximum, sizeof(maximum) - 1, 1, UINT64_MAX);
    parse_case(parse, "sequence", (const unsigned char *)"[42]", 4, 1, 42);
    parse_case(parse, "nested", nested, sizeof(nested) - 1, 1, 17);
    parse_case(parse, "duplicate", duplicate, sizeof(duplicate) - 1, 0, 0);
    parse_case(parse, "missing", (const unsigned char *)"{}", 2, 0, 0);
    parse_case(parse, "wrong-type", wrong_type, sizeof(wrong_type) - 1, 0, 0);
    parse_case(parse, "incomplete", (const unsigned char *)"{", 1, 0, 0);
    memset(padded, ' ', sizeof(padded)); memcpy(padded, object, sizeof(object) - 1);
    parse_case(parse, "large-parser", padded, sizeof(padded), 1, 0);
    next_case(next, "missing", "inputs/state", 0, NULL, 0, 1, 1001);
    next_case(next, "repeated", "inputs/state", 0, NULL, 0, 1, 1002);
    next_case(next, "nested", "inputs/state", 1, nested, sizeof(nested) - 1, 1, 18);
    next_case(next, "maximum", "inputs/state", 1, maximum, sizeof(maximum) - 1, 0, 0);
    next_case(next, "incomplete", "inputs/state", 1, (const unsigned char *)"{", 1, 0, 0);
    next_case(next, "at-capacity", "inputs/state", 1, padded, 4096, 1, 1);
    next_case(next, "over-capacity", "inputs/state", 1, padded, 4097, 0, 0);
    next_case(next, "raw-path", "inputs/raw-\xff-state", 0, NULL, 0, 1, 1001);
    puts("SUMMARY 9 8");
    need(fflush(stdout) == 0 && !ferror(stdout), "complete consumer output");
    /* The public contract requires process-long image lifetime. */
    (void)library;
    return 0;
}
