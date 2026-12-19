#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "worker_journal_ack_append_v2.h"
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <unistd.h>
#include <time.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "ownership check line %d\n", __LINE__); return 1; } } while (0)
static int put(const char *path, const void *bytes, size_t length) {
    int fd = open(path, O_CREAT | O_TRUNC | O_WRONLY | O_CLOEXEC, 0600);
    if (fd < 0) return 0;
    size_t done = 0;
    while (done < length) {
        ssize_t n = write(fd, (const uint8_t *)bytes + done, length - done);
        if (n <= 0) { close(fd); return 0; }
        done += (size_t)n;
    }
    return close(fd) == 0;
}
static uint64_t milliseconds(void) {
    struct timespec value;
    if (clock_gettime(CLOCK_REALTIME, &value) || value.tv_sec < 0) exit(72);
    return (uint64_t)value.tv_sec * 1000 + (uint64_t)value.tv_nsec / 1000000;
}
static uint64_t append(const char *path, uint64_t result[8], void **owner) {
    static unsigned calls;
    const char status[] = "accepted";
    uint64_t fields[18] = {0}, output[20] = {0}, words[32] = {0};
    uint8_t packet[264];
    fields[0] = UINT64_C(0x0031304246414a57); fields[1] = 144; fields[2] = 7;
    fields[3] = 1; fields[4] = (uint64_t)(uintptr_t)status; fields[5] = 8;
    words[0] = UINT64_C(0x3130524b43414a57); words[1] = sizeof packet;
    words[10] = UINT64_MAX; words[12] = words[13] = UINT64_MAX;
    words[14] = 7; words[15] = 1; words[17] = 8; words[26] = 8;
    memcpy(packet, words, sizeof words); memcpy(packet + 256, status, 8);
    uint64_t lower = milliseconds(), code;
    if (calls++ % 2) {
        code = trnm_worker_journal_append_ack_v2((const uint8_t *)path, strlen(path),
            packet, sizeof packet, output, owner);
    } else {
        code = trnm_worker_journal_append_ack_borrowed_v2((const uint8_t *)path, strlen(path),
            (const uint8_t *)fields, sizeof fields, output, owner);
    }
    uint64_t upper = milliseconds();
    if (output[0] != UINT64_C(0x0032304f41414a57) || output[1] != 3 ||
        output[4] != UINT64_C(0x3130524b4c435757) || output[5] != 3 || output[6] ||
        output[9] < lower || output[9] > upper || output[10] || output[11]) exit(72);
    memcpy(result, output + 12, 64);
    return code;
}
static int check_loan(void *owner, uint64_t kind, const uint8_t *expected, size_t bytes,
                      size_t raw, size_t offset, uint64_t status) {
    uint64_t context[16] = {0};
    const uint8_t *view = NULL;
    size_t length = 0;
    if (trnm_worker_journal_append_diagnostic_context_v2(owner, context) ||
        trnm_worker_journal_append_diagnostic_view_v2(owner, &view, &length)) return 0;
    return context[0] == UINT64_C(0x0032305844414a57) && context[1] == kind &&
           context[2] == raw && context[3] == offset && context[4] == bytes &&
           context[5] >= 1 && context[6] == raw && context[7] == 67117056 &&
           context[8] == status && length == bytes && (!bytes || !memcmp(view, expected, bytes));
}
int main(int argc, char **argv) {
    CHECK(argc == 2);
    char utf8_path[4096], json_path[4096], moved[4096];
    CHECK(snprintf(utf8_path, sizeof utf8_path, "%s/utf8", argv[1]) > 0);
    CHECK(snprintf(json_path, sizeof json_path, "%s/json", argv[1]) > 0);
    CHECK(snprintf(moved, sizeof moved, "%s/moved", argv[1]) > 0);
    const uint8_t utf8[] = {'t','r','u','e','\n',0xe1,0x80,'x','\n'};
    const uint8_t json[] = {'n','u','l','l','\r','\n',' ','\t','[','1',',',']','\r','\n'};
    const uint8_t line[] = {' ','\t','[','1',',',']'};
    CHECK(put(utf8_path, utf8, sizeof utf8) && put(json_path, json, sizeof json));
    uint64_t a[8] = {0}, b[8] = {0};
    void *first = NULL, *second = NULL;
    uint64_t sa = append(utf8_path, a, &first), sb = append(json_path, b, &second);
    CHECK(sa == (UINT64_C(6) << 32) && first && second && first != second && (sb >> 32) == 9);
    CHECK(a[0] == UINT64_C(0x0032305050414a57) && b[0] == a[0]);
    CHECK(a[6] == 5 && a[7] == 2 && b[5] == 2);
    CHECK(check_loan(first, 1, utf8, sizeof utf8, sizeof utf8, 0, sa));
    CHECK(check_loan(second, 2, line, sizeof line, sizeof json, 6, sb));
    /* Ordinary file operations prove these are already-owned bytes. The
     * failed native File has been unlocked and closed before publication. */
    int fd = open(utf8_path, O_RDWR | O_CLOEXEC);
    CHECK(fd >= 0 && flock(fd, LOCK_EX | LOCK_NB) == 0);
    CHECK(flock(fd, LOCK_UN) == 0 && close(fd) == 0);
    CHECK(rename(utf8_path, moved) == 0 && put(utf8_path, "false\n", 6));
    CHECK(unlink(json_path) == 0);
    CHECK(check_loan(first, 1, utf8, sizeof utf8, sizeof utf8, 0, sa));
    CHECK(check_loan(second, 2, line, sizeof line, sizeof json, 6, sb));
    CHECK(trnm_worker_journal_append_diagnostic_release_v2(second) == 0);
    second = NULL;
    CHECK(check_loan(first, 1, utf8, sizeof utf8, sizeof utf8, 0, sa));
    CHECK(trnm_worker_journal_append_diagnostic_release_v2(first) == 0);
    first = NULL;
    /* Repeated independent lifetimes, including a successful subsequent
     * transaction, do not borrow a singleton scratch result or journal fd. */
    for (unsigned i = 0; i < 32; ++i) {
        CHECK(put(json_path, json, sizeof json));
        sb = append(json_path, b, &second);
        CHECK(second && check_loan(second, 2, line, sizeof line, sizeof json, 6, sb));
        CHECK(trnm_worker_journal_append_diagnostic_release_v2(second) == 0);
        second = NULL;
    }
    CHECK(append(utf8_path, a, &first) == 0 && first == NULL);
    puts("ACK_OWNERS_PASS 35");
    return 0;
}
