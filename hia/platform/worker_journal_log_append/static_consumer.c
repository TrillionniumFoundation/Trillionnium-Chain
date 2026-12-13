/* Ordinary static Event/Progress/Ack consumer. All work is performed by the
 * genuine linked owners; expected strings below are independent observations. */
#define _POSIX_C_SOURCE 200809L
#include "worker_journal_log_append.h"
#include "../worker_journal_ack_append/worker_journal_ack_append.h"
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#define CANARY UINT64_C(0xa7a7a7a7a7a7a7a7)
#define LOG_MAGIC UINT64_C(0x00313050414c4a57)
#define APPEND_MAGIC UINT64_C(0x0031305050414a57)
#define ACK_MAGIC UINT64_C(0x0031304f41414a57)
#define CLOCK_MAGIC UINT64_C(0x3130524b4c435757)

static void require(int value, const char *message) {
    if (!value) { fprintf(stderr, "%s\n", message); exit(74); }
}

static size_t log_record(unsigned char out[1024], unsigned kind, int maximum) {
    uint64_t w[32] = {0};
    const unsigned char *fields[4] = {
        (const unsigned char *)"run", (const unsigned char *)"line\nnext",
        (const unsigned char *)"quote\"slash\\", (const unsigned char *)"reason"
    };
    w[0] = UINT64_C(0x313052474f4c4a57); w[2] = kind;
    w[12] = w[13] = w[14] = maximum ? UINT64_MAX : 0;
    unsigned count = kind == 1 ? 4 : 3;
    w[15] = ((uint64_t)1 << count) - 1;
    if (kind == 1 && maximum) {
        w[3] = UINT64_C(2147483648); w[4] = UINT64_C(2147483647);
    }
    size_t arena = 0;
    for (unsigned i = 0; i < count; ++i) {
        size_t n = strlen((const char *)fields[i]);
        w[16 + i * 2] = arena; w[17 + i * 2] = n;
        memcpy(out + 256 + arena, fields[i], n); arena += n;
    }
    w[28] = arena; w[1] = 256 + arena;
    memcpy(out, w, sizeof(w));
    return 256 + arena;
}

static uint64_t milliseconds(void) {
    struct timespec value;
    require(clock_gettime(CLOCK_REALTIME, &value) == 0 && value.tv_sec >= 0,
            "ordinary consumer clock failed");
    require((uint64_t)value.tv_sec <= UINT64_MAX / 1000, "clock observation extent");
    return (uint64_t)value.tv_sec * 1000 + (uint64_t)value.tv_nsec / 1000000;
}

static void file_is(const char *path, const char *expected) {
    unsigned char raw[16384];
    FILE *file = fopen(path, "rb");
    require(file != NULL, "open complete mixed journal");
    size_t n = fread(raw, 1, sizeof(raw), file);
    require(!ferror(file) && n == strlen(expected) && !memcmp(raw, expected, n)
            && fgetc(file) == EOF && fclose(file) == 0, "complete mixed journal bytes differ");
}

static void check_unlocked(const char *path) {
    int fd = open(path, O_RDWR | O_CLOEXEC);
    require(fd >= 0 && flock(fd, LOCK_EX | LOCK_NB) == 0, "shared owner retained lock");
    require(flock(fd, LOCK_UN) == 0 && close(fd) == 0, "release observed lock");
}

static void observation(const char *label, uint64_t status, const uint64_t *words, size_t count) {
    printf("{\"kind\":\"operation\",\"case\":\"%s\",\"status\":%" PRIu64 ",\"result\":[",
           label, status);
    for (size_t i = 0; i < count; ++i) printf("%s%" PRIu64, i ? "," : "", words[i]);
    puts("],\"input_preserved\":true,\"result_canaries\":true}");
}

static uint64_t invoke_log(const char *label, unsigned kind, const char *path,
                           const unsigned char input[1024], size_t length,
                           uint64_t result[12]) {
    struct { uint64_t prefix[2]; trnm_worker_journal_log_append_result result; uint64_t suffix[2]; } out;
    unsigned char before[1024], path_before[4096];
    size_t path_length = strlen(path);
    require(path_length < sizeof(path_before), "live caller path extent");
    memcpy(before, input, sizeof(before)); memcpy(path_before, path, path_length + 1);
    memset(&out, 0xa7, sizeof(out));
    uint64_t status = (kind == 1 ? trnm_worker_journal_log_append_event_v1 :
                       trnm_worker_journal_log_append_progress_v1)(
        (const uint8_t *)path, path_length, input, length, &out.result);
    require(!memcmp(before, input, sizeof(before)) && !memcmp(path_before, path, path_length + 1),
            "native Log changed live caller input");
    require(out.prefix[0] == CANARY && out.prefix[1] == CANARY &&
            out.suffix[0] == CANARY && out.suffix[1] == CANARY, "Log result canaries changed");
    memcpy(result, &out.result, sizeof(out.result));
    require(result[0] == LOG_MAGIC, "Log result magic differs");
    observation(label, status, result, 12);
    return status;
}

static uint64_t invoke_ack(const char *label, const char *path, uint64_t task,
                           uint64_t result[20]) {
    uint64_t frame[32] = {0};
    unsigned char record[264], before[264], path_before[4096];
    struct { uint64_t prefix[2], words[20], suffix[2]; } out;
    frame[0] = UINT64_C(0x3130524b43414a57); frame[1] = sizeof(record);
    frame[10] = UINT64_MAX; frame[12] = frame[13] = UINT64_MAX;
    frame[14] = task; frame[15] = 1; frame[17] = 8; frame[26] = 8;
    memcpy(record, frame, sizeof(frame)); memcpy(record + 256, "accepted", 8);
    memcpy(before, record, sizeof(record));
    size_t n = strlen(path);
    require(n < sizeof(path_before), "Ack path observation extent");
    memcpy(path_before, path, n + 1); memset(&out, 0xa7, sizeof(out));
    uint64_t lower = milliseconds();
    uint64_t status = trnm_worker_journal_append_ack_v1(
        (const unsigned char *)path, n, record, sizeof(record), (unsigned char *)out.words);
    uint64_t upper = milliseconds();
    require(!memcmp(before, record, sizeof(record)) && !memcmp(path_before, path, n + 1),
            "native Ack changed mixed caller input");
    require(out.prefix[0] == CANARY && out.prefix[1] == CANARY &&
            out.suffix[0] == CANARY && out.suffix[1] == CANARY, "Ack result canaries changed");
    require(out.words[0] == ACK_MAGIC && out.words[1] == 3 && out.words[3] == 0 &&
            out.words[4] == CLOCK_MAGIC && out.words[5] == 3 && out.words[6] == 0 &&
            out.words[9] >= lower && out.words[9] <= upper && out.words[10] == 0 &&
            out.words[11] == 0 && out.words[12] == APPEND_MAGIC, "Ack phase/clock/append result differs");
    memcpy(result, out.words, sizeof(out.words)); observation(label, status, result, 20);
    return status;
}

static void append_expected(char expected[16384], const char *line) {
    size_t a = strlen(expected), b = strlen(line);
    require(a + b < 16384, "complete observation capacity");
    memcpy(expected + a, line, b + 1);
}

int main(int argc, char **argv) {
    require(argc == 2, "one owned fixture directory is required");
    char path[4096], broken[4096], absent[4096], expected[16384] = "", line[1024];
    int n = snprintf(path, sizeof(path), "%s/mixed.jsonl", argv[1]);
    require(n > 0 && (size_t)n < sizeof(path), "mixed path extent");
    n = snprintf(broken, sizeof(broken), "%s/broken.jsonl", argv[1]);
    require(n > 0 && (size_t)n < sizeof(broken), "broken path extent");
    n = snprintf(absent, sizeof(absent), "%s/never-created/child.jsonl", argv[1]);
    require(n > 0 && (size_t)n < sizeof(absent), "absent path extent");
    unsigned char event[1024], progress[1024], malformed[1024];
    memset(event, 0xa7, sizeof(event)); memset(progress, 0xa7, sizeof(progress));
    size_t en = log_record(event, 1, 1), pn = log_record(progress, 2, 1);
    const char *event_line = "{\"ts_unix_ms\":340282366920938463463374607431768211455,\"run_id\":\"run\",\"event_type\":\"line\\nnext\",\"task_id\":18446744073709551615,\"status\":\"quote\\\"slash\\\\\",\"reason_code\":\"reason\",\"commit_rc\":-2147483648,\"reveal_rc\":2147483647}\n";
    const char *progress_line = "{\"ts_unix_ms\":340282366920938463463374607431768211455,\"run_id\":\"run\",\"task_id\":18446744073709551615,\"state\":\"line\\nnext\",\"note\":\"quote\\\"slash\\\\\"}\n";
    uint64_t log[12], ack[20];
    for (unsigned round = 0; round < 4; ++round) {
        char label[48];
        require(snprintf(label, sizeof(label), "event-%u", round) > 0, "event label");
        require(invoke_log(label, 1, path, event, en, log) == 0 && log[1] == 2 &&
                log[2] + 1 == strlen(event_line) && log[3] == 0 && log[4] == APPEND_MAGIC,
                "real static Event append differs");
        append_expected(expected, event_line); file_is(path, expected); check_unlocked(path);
        require(snprintf(label, sizeof(label), "progress-%u", round) > 0, "progress label");
        require(invoke_log(label, 2, path, progress, pn, log) == 0 && log[1] == 2 &&
                log[2] + 1 == strlen(progress_line) && log[3] == 0 && log[4] == APPEND_MAGIC,
                "real static Progress append differs");
        append_expected(expected, progress_line); file_is(path, expected); check_unlocked(path);
        require(snprintf(label, sizeof(label), "ack-%u", round) > 0, "Ack label");
        uint64_t task = round % 2 ? UINT64_MAX : 0;
        require(invoke_ack(label, path, task, ack) == 0, "real static mixed Ack append failed");
        n = snprintf(line, sizeof(line), "{\"ts_unix_ms\":%" PRIu64 ",\"task_id\":%" PRIu64
            ",\"status\":\"accepted\",\"commit_tx_hash\":null,\"reveal_tx_hash\":null,\"reason_code\":null,\"run_id\":null}\n", ack[9], task);
        require(n > 0 && (size_t)n < sizeof(line) && ack[2] + 1 == (uint64_t)n, "mixed Ack bytes");
        append_expected(expected, line); file_is(path, expected); check_unlocked(path);
        require(snprintf(label, sizeof(label), "wrong-kind-%u", round) > 0, "refusal label");
        require(invoke_log(label, 1, path, progress, pn, log) == ((UINT64_C(10) << 32) | 102)
                && log[1] == 1 && log[2] == 0 && log[3] == 102, "wrong-kind refusal differs");
        for (unsigned i = 4; i < 12; ++i) require(log[i] == 0, "private refusal entered append");
        file_is(path, expected); check_unlocked(path);
    }
    memcpy(malformed, progress, sizeof(malformed)); malformed[0] = 0;
    require(invoke_log("malformed-record", 2, absent, malformed, pn, log) ==
            ((UINT64_C(10) << 32) | 102) && access(absent, F_OK) == -1, "malformed frame made a file");
    require(invoke_log("empty-record", 2, absent, progress, 0, log) ==
            ((UINT64_C(10) << 32) | 102) && access(absent, F_OK) == -1, "empty frame made a file");
    int fd = open(broken, O_CREAT | O_EXCL | O_WRONLY | O_CLOEXEC, 0600);
    require(fd >= 0 && write(fd, "{\n", 2) == 2 && close(fd) == 0, "create malformed history");
    require(invoke_log("event-history-error", 1, broken, event, en, log) == ((UINT64_C(9) << 32) | 2)
            && log[1] == 2 && log[4] == APPEND_MAGIC && log[7] == 3 && log[8] == 2 && log[9] == 2,
            "Event history diagnostic differs");
    file_is(broken, "{\n"); check_unlocked(broken);
    require(invoke_ack("ack-history-error", broken, 7, ack) == ((UINT64_C(9) << 32) | 2)
            && ack[15] == 3 && ack[16] == 2 && ack[17] == 2, "Ack history diagnostic differs");
    file_is(broken, "{\n"); check_unlocked(broken);
    require(invoke_log("progress-history-error", 2, broken, progress, pn, log) ==
            ((UINT64_C(9) << 32) | 2) && log[1] == 2 && log[7] == 3 && log[8] == 2 && log[9] == 2,
            "Progress history diagnostic differs");
    file_is(broken, "{\n"); check_unlocked(broken);
    fd = open(broken, O_WRONLY | O_TRUNC | O_CLOEXEC);
    require(fd >= 0 && close(fd) == 0, "repair owned empty history");
    require(invoke_log("recovery-after-mixed-errors", 2, broken, progress, pn, log) == 0,
            "same process failed to recover after mixed errors");
    file_is(broken, progress_line); check_unlocked(broken);
    unsigned char untouched[96], before[96];
    memset(untouched, 0xa7, sizeof(untouched)); memcpy(before, untouched, sizeof(before));
    require(trnm_worker_journal_log_append_event_v1(NULL, 1, event, en,
            (trnm_worker_journal_log_append_result *)(void *)untouched) == ((UINT64_C(4) << 32) | 1)
            && !memcmp(before, untouched, sizeof(before)), "initial Log refusal changed output");
    require(trnm_worker_journal_log_append_progress_v1((const uint8_t *)path, strlen(path), progress,
            pn, NULL) == ((UINT64_C(4) << 32) | 1), "missing result refusal differs");
    file_is(path, expected);
    struct stat metadata;
    require(stat(path, &metadata) == 0 && S_ISREG(metadata.st_mode) &&
            (metadata.st_mode & 0777) == 0600 && metadata.st_uid == getuid() && metadata.st_nlink == 1,
            "shared journal metadata differs");
    puts("{\"kind\":\"summary\",\"status\":\"PASS\",\"log_operations\":17,\"ack_operations\":5,"
         "\"initial_refusals\":2,\"complete_file_bytes\":true,\"input_preserved\":true,"
         "\"result_canaries\":true,\"live_lock_released\":true,\"mixed_recovery\":true,"
         "\"one_linked_append_owner\":true,\"no_runtime_observer\":true}");
    return 0;
}
