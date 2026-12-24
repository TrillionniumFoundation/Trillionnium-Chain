#include "worker_journal_append.h"
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#ifdef __cplusplus
static_assert(sizeof(trnm_worker_journal_append_result) == 64, "append result ABI");
#else
_Static_assert(sizeof(trnm_worker_journal_append_result) == 64, "append result ABI");
#endif

struct guarded_result {
    uint64_t before;
    trnm_worker_journal_append_result value;
    uint64_t after;
};
static void path_join(char *out, size_t capacity, const char *root, const char *suffix) {
    int n = snprintf(out, capacity, "%s/%s", root, suffix);
    if (n < 0 || (size_t)n >= capacity) exit(2);
}
static uint64_t invoke(char *path, uint8_t *line, size_t length,
                       struct guarded_result *result) {
    result->before = UINT64_C(0x123456789abcdef0);
    result->after = UINT64_C(0xfedcba9876543210);
    memset(&result->value, 0xa7, sizeof(result->value));
    uint64_t status = trnm_worker_journal_append_v1(
        (const uint8_t *)path, (uint64_t)strlen(path), line, (uint64_t)length, &result->value);
    if (result->before != UINT64_C(0x123456789abcdef0)
        || result->after != UINT64_C(0xfedcba9876543210)
        || result->value.magic != UINT64_C(0x0031305050414a57)) exit(3);
    return status;
}
int main(int argc, char **argv) {
    if (argc != 2) return 2;
    char path[4096];
    struct guarded_result result;
    uint8_t first[] = "{\"a\":1}";
    uint8_t second[] = "true";
    path_join(path, sizeof(path), argv[1], "new/nested/log");
    if (invoke(path, first, sizeof(first)-1, &result) != 0
        || memcmp(first, "{\"a\":1}", sizeof(first)) != 0) return 10;
    if (invoke(path, second, sizeof(second)-1, &result) != 0
        || memcmp(second, "true", sizeof(second)) != 0) return 11;
    FILE *stream = fopen(path, "rb");
    if (stream == NULL) return 12;
    uint8_t actual[32];
    size_t count = fread(actual, 1, sizeof(actual), stream);
    int closed = fclose(stream);
    if (closed != 0 || count != 13 || memcmp(actual, "{\"a\":1}\ntrue\n", 13) != 0) return 13;

    uint8_t broken[] = "not-json\n";
    path_join(path, sizeof(path), argv[1], "never/log");
    if (invoke(path, broken, sizeof(broken)-1, &result) != ((UINT64_C(3)<<32)|11)) return 20;
    path_join(path, sizeof(path), argv[1], "never");
    struct stat metadata;
    if (stat(path, &metadata) == 0 || errno != ENOENT) return 21;

    uint8_t range[] = "{\"x\":1e999,\"x\":0}";
    path_join(path, sizeof(path), argv[1], "json-refused/log");
    if (invoke(path, range, sizeof(range)-1, &result) != ((UINT64_C(9)<<32)|13)
        || result.value.json_code != 13 || result.value.json_category != 1
        || result.value.json_line != 1 || result.value.json_column == 0
        || result.value.json_phase != 1) return 30;

    const size_t repeated = 64u * 1024u * 1024u;
    const size_t length = repeated + 2;
    uint8_t *large = (uint8_t *)malloc(length);
    if (large == NULL) return 40;
    large[0] = '"';
    memset(large+1, 'a', repeated);
    large[length-1] = '"';
    path_join(path, sizeof(path), argv[1], "large/nested/log");
    uint64_t status = invoke(path, large, length, &result);
    if (large[0] != '"' || large[length-1] != '"' || large[1] != 'a') return 41;
    free(large);
    if (status != ((UINT64_C(3)<<32)|8)) return 42;
    if (stat(path, &metadata) != 0 || !S_ISREG(metadata.st_mode)
        || metadata.st_size != 0 || (metadata.st_mode & 0777) != 0600) return 43;
    puts("C_CALLS_PASS 5");
    return 0;
}
