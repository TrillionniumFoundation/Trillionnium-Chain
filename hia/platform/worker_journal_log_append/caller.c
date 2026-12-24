/* Ordinary owned-buffer public clients; compiled separately as C11 and C++17. */
#include "worker_journal_log_append.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "client check failed at %d\n", __LINE__); return 1; } } while (0)
static size_t dto(unsigned char *out, unsigned kind) {
    uint64_t w[32] = {0};
    const char *fields[] = {"run", "line\nnext", "quote\"slash\\", "reason"};
    w[0] = UINT64_C(0x313052474f4c4a57); w[2] = kind;
    w[12] = UINT64_MAX; w[13] = UINT64_MAX; w[14] = UINT64_MAX;
    unsigned count = kind == 1 ? 4 : 3;
    if (kind == 1) { w[3] = UINT64_C(2147483648); w[4] = UINT64_C(2147483647); }
    w[15] = ((uint64_t)1 << count) - 1;
    size_t arena = 0;
    for (unsigned i = 0; i < count; ++i) {
        size_t n = strlen(fields[i]);
        w[16+2*i] = arena; w[17+2*i] = n;
        memcpy(out + 256 + arena, fields[i], n); arena += n;
    }
    w[28] = arena; w[1] = 256 + arena;
    memcpy(out, w, sizeof(w));
    return 256 + arena;
}
static int file_is(const char *path, const char *expected) {
    unsigned char raw[2048];
    FILE *file = fopen(path, "rb");
    if (!file) return 0;
    size_t n = fread(raw, 1, sizeof(raw), file);
    int valid = !ferror(file) && n == strlen(expected) && !memcmp(raw, expected, n);
    return fclose(file) == 0 && valid;
}
int main(int argc, char **argv) {
    CHECK(argc == 2);
    char path[1024], absent[1024];
    CHECK(snprintf(path, sizeof(path), "%s/log", argv[1]) > 0);
    CHECK(snprintf(absent, sizeof(absent), "%s/not-created/child/log", argv[1]) > 0);
    unsigned char event[512], progress[512], event_before[512], progress_before[512];
    memset(event, 0xa7, sizeof(event)); memset(progress, 0xa7, sizeof(progress));
    size_t event_n = dto(event, 1), progress_n = dto(progress, 2);
    memcpy(event_before, event, sizeof(event)); memcpy(progress_before, progress, sizeof(progress));
    struct { uint64_t a[2]; trnm_worker_journal_log_append_result r; uint64_t z[2]; } out;
    memset(&out, 0xa7, sizeof(out));
    uint64_t status = trnm_worker_journal_log_append_event_v1(
        (const uint8_t *)path, strlen(path), event, event_n, &out.r);
    CHECK(status == 0 && out.r.phase == 2 && out.r.encoder_status == 0);
    CHECK(out.r.magic == UINT64_C(0x00313050414c4a57));
    CHECK(out.r.append_result[0] == UINT64_C(0x0031305050414a57));
    const char *first = "{\"ts_unix_ms\":340282366920938463463374607431768211455,\"run_id\":\"run\",\"event_type\":\"line\\nnext\",\"task_id\":18446744073709551615,\"status\":\"quote\\\"slash\\\\\",\"reason_code\":\"reason\",\"commit_rc\":-2147483648,\"reveal_rc\":2147483647}\n";
    CHECK(out.r.json_bytes + 1 == strlen(first) && file_is(path, first));
    status = trnm_worker_journal_log_append_progress_v1(
        (const uint8_t *)path, strlen(path), progress, progress_n, &out.r);
    CHECK(status == 0 && out.r.phase == 2);
    const char *second = "{\"ts_unix_ms\":340282366920938463463374607431768211455,\"run_id\":\"run\",\"task_id\":18446744073709551615,\"state\":\"line\\nnext\",\"note\":\"quote\\\"slash\\\\\"}\n";
    char both[2048];
    CHECK(snprintf(both, sizeof(both), "%s%s", first, second) > 0);
    CHECK(out.r.json_bytes + 1 == strlen(second) && file_is(path, both));
    status = trnm_worker_journal_log_append_event_v1(
        (const uint8_t *)path, strlen(path), progress, progress_n, &out.r);
    CHECK(status == ((UINT64_C(10) << 32) | 102) && out.r.phase == 1 &&
          out.r.encoder_status == 102 && out.r.json_bytes == 0 && file_is(path, both));
    for (unsigned i = 0; i < 8; ++i) CHECK(out.r.append_result[i] == 0);
    unsigned char malformed[512]; memcpy(malformed, progress, sizeof(malformed)); malformed[0] = 0;
    status = trnm_worker_journal_log_append_progress_v1(
        (const uint8_t *)absent, strlen(absent), malformed, progress_n, &out.r);
    CHECK(status == ((UINT64_C(10) << 32) | 102) && access(absent, F_OK) == -1);
    status = trnm_worker_journal_log_append_event_v1(
        (const uint8_t *)path, strlen(path), event, event_n, NULL);
    CHECK(status == ((UINT64_C(4) << 32) | 1) && file_is(path, both));
    FILE *file = fopen(path, "wb"); CHECK(file != NULL);
    CHECK(fwrite("x\n", 1, 2, file) == 2 && fclose(file) == 0);
    status = trnm_worker_journal_log_append_event_v1(
        (const uint8_t *)path, strlen(path), event, event_n, &out.r);
    CHECK(status == ((UINT64_C(9) << 32) | 9) && out.r.phase == 2 &&
          out.r.append_result[5] == 2 && file_is(path, "x\n"));
    status = trnm_worker_journal_log_append_progress_v1(
        (const uint8_t *)absent, strlen(absent), progress, 0, &out.r);
    CHECK(status == ((UINT64_C(10) << 32) | 102) && out.r.phase == 1 && access(absent, F_OK) == -1);
    CHECK(!memcmp(event, event_before, sizeof(event)) && !memcmp(progress, progress_before, sizeof(progress)));
    CHECK(out.a[0] == UINT64_C(0xa7a7a7a7a7a7a7a7) && out.a[1] == out.a[0] &&
          out.z[0] == out.a[0] && out.z[1] == out.a[0]);
    puts("C_CALLS_PASS 7");
    return 0;
}
