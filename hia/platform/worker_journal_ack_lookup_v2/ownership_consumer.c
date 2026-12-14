#define _POSIX_C_SOURCE 200809L
#include "worker_journal_ack_lookup_v2.h"
#include <fcntl.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <unistd.h>
#include "original_caller.c"

static uint64_t calls = 0;
#define CALL(x) (++calls, (x))
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "lookup ownership check failed at %d\n", __LINE__); return 1; } } while (0)

typedef trnm_worker_journal_ack_lookup_owner_v2 set_owner;
typedef trnm_worker_journal_ack_lookup_diagnostic_v2 failed_owner;

static const uint8_t good[] =
    "{\"ts_unix_ms\":1,\"task_id\":0,\"status\":\"accepted\"}\n"
    "{\"ts_unix_ms\":1,\"task_id\":9223372036854775808,\"status\":\"accepted\"}\n"
    "{\"ts_unix_ms\":340282366920938463463374607431768211455,\"task_id\":18446744073709551615,\"status\":\"accepted\"}\n";
static const uint8_t changed[] = "{\"ts_unix_ms\":1,\"task_id\":7,\"status\":\"accepted\"}\n";
static const uint8_t bad_utf8[] = "{}\n \xf0\x9f\n";
static const uint8_t bad_json[] =
    "{\"ts_unix_ms\":1,\"task_id\":7,\"status\":\"accepted\"}\r\n"
    "  {\"ts_unix_ms\":0,\"task_id\":\"\\u4e2d\",\"status\":\"accepted\"} \r\n";

static int write_file(const char *path, const uint8_t *raw, size_t size) {
    int fd = open(path, O_WRONLY | O_CREAT | O_TRUNC, 0600);
    size_t at = 0;
    CHECK(fd >= 0);
    CHECK(fchmod(fd, 0600) == 0);
    while (at < size) {
        ssize_t written = write(fd, raw + at, size - at);
        CHECK(written > 0);
        at += (size_t)written;
    }
    CHECK(close(fd) == 0);
    return 0;
}

static int unlocked(const char *path) {
    int fd = open(path, O_RDONLY);
    CHECK(fd >= 0);
    CHECK(flock(fd, LOCK_EX | LOCK_NB) == 0);
    CHECK(close(fd) == 0);
    return 0;
}

static int success_diagnostic(const uint64_t *diag) {
    unsigned i;
    CHECK(diag[0] == UINT64_C(0x0032524552544a57) && diag[1] == 1);
    for (i = 2; i < 40; ++i) CHECK(diag[i] == 0);
    return 0;
}

static int retained_sets(const char *path) {
    set_owner *first = NULL, *second = NULL;
    failed_owner *failure = NULL;
    const uint8_t *wire = NULL;
    uint64_t size = 0, present = 55, diagnostic[40];
    uint8_t saved[40];
    CHECK(write_file(path, good, sizeof(good) - 1) == 0);
    CHECK(CALL(trnm_worker_journal_ack_lookup_load_v2((const uint8_t *)path, strlen(path), &first, diagnostic, &failure)) == 0);
    CHECK(first && !failure && success_diagnostic(diagnostic) == 0);
    CHECK(CALL(trnm_worker_journal_ack_lookup_view_v2(first, &wire, &size)) == 0 && size == sizeof(saved));
    memcpy(saved, wire, sizeof(saved));
    CHECK(unlocked(path) == 0 && write_file(path, changed, sizeof(changed) - 1) == 0);
    CHECK(CALL(trnm_worker_journal_ack_lookup_load_v2((const uint8_t *)path, strlen(path), &second, diagnostic, &failure)) == 0);
    CHECK(second && first != second && !failure);
    CHECK(CALL(trnm_worker_journal_ack_lookup_contains_v2(first, UINT64_MAX, &present)) == 0 && present == 1);
    CHECK(CALL(trnm_worker_journal_ack_lookup_contains_v2(second, UINT64_MAX, &present)) == 0 && present == 0);
    CHECK(CALL(trnm_worker_journal_ack_lookup_is_task_acked_v2((const uint8_t *)path, strlen(path), 7, &present, diagnostic, &failure)) == 0);
    CHECK(present == 1 && !failure && success_diagnostic(diagnostic) == 0);
    CHECK(CALL(trnm_worker_journal_ack_lookup_release_v2(second)) == 0);
    CHECK(unlink(path) == 0 && memcmp(wire, saved, sizeof(saved)) == 0);
    CHECK(CALL(trnm_worker_journal_ack_lookup_contains_v2(first, UINT64_MAX, &present)) == 0 && present == 1);
    CHECK(CALL(trnm_worker_journal_ack_lookup_release_v2(first)) == 0);
    return 0;
}

static int failed_loans(const char *path, const uint8_t *raw, size_t size, uint64_t kind, int replace_path) {
    set_owner *set = NULL, *later = NULL;
    failed_owner *first = NULL, *second = NULL, *none = NULL;
    const uint8_t *left = NULL, *right = NULL;
    uint64_t left_size = 0, right_size = 0, left_context[16], right_context[16];
    uint64_t diagnostic[40], direct_diagnostic[40], present = 55, status;
    char replacement[4096];
    CHECK(write_file(path, raw, size) == 0);
    status = CALL(trnm_worker_journal_ack_lookup_load_v2((const uint8_t *)path, strlen(path), &set, diagnostic, &first));
    CHECK((kind == 1 ? status == (UINT64_C(6) << 32) : (status >> 32) == 9));
    CHECK(!set && first && diagnostic[2] == kind);
    CHECK(CALL(trnm_worker_journal_ack_lookup_is_task_acked_v2((const uint8_t *)path, strlen(path), 7,
          &present, direct_diagnostic, &second)) == status);
    CHECK(present == 55 && second && first != second && memcmp(diagnostic, direct_diagnostic, sizeof(diagnostic)) == 0);
    CHECK(CALL(trnm_worker_journal_ack_lookup_diagnostic_view_v2(first, &left, &left_size)) == 0);
    CHECK(CALL(trnm_worker_journal_ack_lookup_diagnostic_context_v2(first, left_context)) == 0);
    CHECK(CALL(trnm_worker_journal_ack_lookup_diagnostic_view_v2(second, &right, &right_size)) == 0);
    CHECK(CALL(trnm_worker_journal_ack_lookup_diagnostic_context_v2(second, right_context)) == 0);
    CHECK(left_context[0] == UINT64_C(0x003230444c414a57) && right_context[0] == left_context[0]);
    CHECK(left_context[1] == kind && right_context[1] == kind && left_context[2] == size && right_context[2] == size);
    CHECK(left_context[3] <= size && left_context[4] <= size - left_context[3]);
    CHECK(left_context[3] == right_context[3] && left_size == right_size && left_context[4] == left_size);
    CHECK(left_context[5] >= 1 && right_context[5] >= 1 && left_context[6] == size && right_context[6] == size);
    CHECK(left_context[7] == UINT64_C(67117056) && right_context[7] == left_context[7]);
    CHECK(left_context[8] == status && right_context[8] == status);
    CHECK(memcmp(left, raw + left_context[3], (size_t)left_size) == 0 && memcmp(left, right, (size_t)left_size) == 0);
    if (kind == 1) {
        CHECK(left_context[3] == 0 && left_size == size && left_context[14] == diagnostic[6] && left_context[15] == diagnostic[7]);
    } else {
        CHECK(left_context[9] == 2 && left_context[3] == diagnostic[4] && left_size == diagnostic[5]);
        CHECK(left_context[10] == diagnostic[10] && left_context[11] == diagnostic[11]);
        CHECK(left_context[12] == diagnostic[12] && left_context[13] == diagnostic[13]);
        CHECK(left[0] == ' ' && left[left_size - 1] == ' ');
    }
    CHECK(unlocked(path) == 0);
    if (replace_path) {
        int written = snprintf(replacement, sizeof(replacement), "%s.new", path);
        CHECK(written > 0 && (size_t)written < sizeof(replacement));
        CHECK(write_file(replacement, good, sizeof(good) - 1) == 0 && rename(replacement, path) == 0);
    } else {
        CHECK(unlink(path) == 0);
        CHECK(write_file(path, good, sizeof(good) - 1) == 0);
    }
    CHECK(CALL(trnm_worker_journal_ack_lookup_load_v2((const uint8_t *)path, strlen(path), &later, diagnostic, &none)) == 0);
    CHECK(later && !none && success_diagnostic(diagnostic) == 0);
    CHECK(CALL(trnm_worker_journal_ack_lookup_contains_v2(later, UINT64_MAX, &present)) == 0 && present == 1);
    CHECK(CALL(trnm_worker_journal_ack_lookup_release_v2(later)) == 0);
    CHECK(memcmp(left, raw + left_context[3], (size_t)left_size) == 0 && memcmp(left, right, (size_t)left_size) == 0);
    CHECK(CALL(trnm_worker_journal_ack_lookup_diagnostic_release_v2(second)) == 0);
    CHECK(memcmp(left, raw + left_context[3], (size_t)left_size) == 0);
    CHECK(CALL(trnm_worker_journal_ack_lookup_diagnostic_release_v2(first)) == 0);
    CHECK(unlink(path) == 0);
    return 0;
}

static int missing_set(const char *path) {
    set_owner *owner = NULL;
    failed_owner *failure = NULL;
    const uint8_t *wire = NULL;
    uint64_t size = 0, diagnostic[40], present = 55;
    CHECK(CALL(trnm_worker_journal_ack_lookup_load_v2((const uint8_t *)path, strlen(path), &owner, diagnostic, &failure)) == 0);
    CHECK(owner && !failure && success_diagnostic(diagnostic) == 0);
    CHECK(CALL(trnm_worker_journal_ack_lookup_view_v2(owner, &wire, &size)) == 0);
    CHECK(size == 16 && memcmp(wire, "WJACKS01", 8) == 0);
    CHECK(CALL(trnm_worker_journal_ack_lookup_contains_v2(owner, 7, &present)) == 0 && present == 0);
    CHECK(CALL(trnm_worker_journal_ack_lookup_release_v2(owner)) == 0);
    return 0;
}

int main(int argc, char **argv) {
    char path[4096];
    char *original_argv[2];
    int written;
    CHECK(argc == 2);
    written = snprintf(path, sizeof(path), "%s/journal", argv[1]);
    CHECK(written > 0 && (size_t)written < sizeof(path));
    CHECK(write_file(path, good, sizeof(good) - 1) == 0);
    original_argv[0] = argv[0];
    original_argv[1] = path;
    CHECK(original_public_case(2, original_argv) == 0);
    calls += 6;
    CHECK(retained_sets(path) == 0);
    CHECK(failed_loans(path, bad_utf8, sizeof(bad_utf8) - 1, 1, 1) == 0);
    CHECK(failed_loans(path, bad_utf8, sizeof(bad_utf8) - 1, 1, 0) == 0);
    CHECK(failed_loans(path, bad_json, sizeof(bad_json) - 1, 2, 1) == 0);
    CHECK(failed_loans(path, bad_json, sizeof(bad_json) - 1, 2, 0) == 0);
    CHECK(missing_set(path) == 0);
    printf("{\"status\":\"PASS\",\"public_calls\":%" PRIu64 ",\"original_public_calls\":6,\"failure_cases\":4,\"set_cases\":2}\n", calls);
    return 0;
}
