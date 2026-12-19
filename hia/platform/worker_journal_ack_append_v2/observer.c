#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "worker_journal_ack_append_v2.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>
#include <time.h>

/* Ordinary framing only: no clock override, JSON encoder or journal I/O. */
static int exact(void *out, size_t count) { return !count || fread(out, 1, count, stdin) == count; }
static uint64_t milliseconds(void) {
    struct timespec value;
    if (clock_gettime(CLOCK_REALTIME, &value) || value.tv_sec < 0 ||
        (uint64_t)value.tv_sec > UINT64_MAX / 1000) exit(72);
    return (uint64_t)value.tv_sec * 1000 + (uint64_t)value.tv_nsec / 1000000;
}
int main(void) {
    uint64_t header[4];
    for (;;) {
        if (fread(header, 1, 1, stdin) == 0) return ferror(stdin) ? 74 : 0;
        if (!exact((uint8_t *)header + 1, sizeof(header) - 1) || header[0] < 1 || header[0] > 2 || header[3]) return 64;
        if (header[1] > (uint64_t)PTRDIFF_MAX || header[2] > (uint64_t)PTRDIFF_MAX || header[2] < 256) return 64;
        uint8_t *path = (uint8_t *)malloc(header[1] ? (size_t)header[1] : 1);
        uint8_t *packet = (uint8_t *)malloc((size_t)header[2]);
        uint8_t *original = (uint8_t *)malloc((size_t)header[2]);
        if (!path || !packet || !original) return 71;
        if (!exact(path, (size_t)header[1]) || !exact(packet, (size_t)header[2])) return 64;
        memcpy(original, packet, (size_t)header[2]);
        uint64_t words[32], borrowed[18] = {0}, reply[41] = {0};
        memcpy(words, packet, sizeof words);
        borrowed[0] = UINT64_C(0x0031304246414a57);
        borrowed[1] = sizeof borrowed;
        borrowed[2] = words[14];
        for (unsigned i = 0; i < 5; ++i) {
            uint64_t present = (words[15] >> i) & 1, offset = words[16 + 2 * i], bytes = words[17 + 2 * i];
            if (offset > header[2] - 256 || bytes > header[2] - 256 - offset) return 64;
            borrowed[3 + 3 * i] = present;
            borrowed[4 + 3 * i] = present ? (uint64_t)(uintptr_t)(packet + 256 + offset) : 0;
            borrowed[5 + 3 * i] = present ? bytes : 0;
        }
        uint64_t borrowed_before[18];
        memcpy(borrowed_before, borrowed, sizeof borrowed);
        void *owner = NULL;
        reply[0] = UINT64_C(0x0032304e41414a57);
        reply[22] = milliseconds();
        if (header[0] == 1) {
            reply[1] = trnm_worker_journal_append_ack_v2(path, (size_t)header[1], packet, (size_t)header[2], reply + 2, &owner);
        } else {
            reply[1] = trnm_worker_journal_append_ack_borrowed_v2(path, (size_t)header[1],
                (const uint8_t *)borrowed, sizeof borrowed, reply + 2, &owner);
        }
        reply[23] = milliseconds();
        if (memcmp(original, packet, (size_t)header[2]) || memcmp(borrowed, borrowed_before, sizeof borrowed)) return 72;
        const uint8_t *view = NULL;
        size_t length = 0;
        if (owner) {
            if (trnm_worker_journal_append_diagnostic_context_v2(owner, reply + 24) ||
                trnm_worker_journal_append_diagnostic_view_v2(owner, &view, &length)) return 72;
            reply[40] = (uint64_t)length;
        }
        if (fwrite(reply, 1, sizeof reply, stdout) != sizeof reply ||
            (length && fwrite(view, 1, length, stdout) != length) || fflush(stdout)) return 74;
        if (owner && trnm_worker_journal_append_diagnostic_release_v2(owner)) return 72;
        free(original);
        free(packet);
        free(path);
    }
}
