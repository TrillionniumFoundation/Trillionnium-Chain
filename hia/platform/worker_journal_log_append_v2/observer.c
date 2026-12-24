#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "worker_journal_log_append_v2.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>

/* Ordinary transport only. Inputs are the old complete WJLOGR01 fixtures.
 * No journal read/write, serializer, clock override or error witness occurs. */
static int exact(void *out, size_t bytes) { return !bytes || fread(out, 1, bytes, stdin) == bytes; }
int main(void) {
    uint64_t header[4];
    for (;;) {
        if (!fread(header, 1, 1, stdin)) return ferror(stdin) ? 74 : 0;
        if (!exact((uint8_t *)header + 1, sizeof header - 1) || header[0] < 1 || header[0] > 2 || header[3] > 1) return 64;
        if (header[1] > (uint64_t)PTRDIFF_MAX || header[2] > (uint64_t)PTRDIFF_MAX) return 71;
        uint8_t *path = (uint8_t *)malloc(header[1] ? (size_t)header[1] : 1);
        uint8_t *path_before = (uint8_t *)malloc(header[1] ? (size_t)header[1] : 1);
        uint8_t *packet = (uint8_t *)malloc(header[2] ? (size_t)header[2] : 1);
        uint8_t *packet_before = (uint8_t *)malloc(header[2] ? (size_t)header[2] : 1);
        if (!path || !path_before || !packet || !packet_before) return 71;
        if (!exact(path, (size_t)header[1]) || !exact(packet, (size_t)header[2])) return 64;
        memcpy(path_before, path, (size_t)header[1]);
        memcpy(packet_before, packet, (size_t)header[2]);
        uint64_t fields[16] = {0}, before[16], reply[31] = {0}, result[14] = {0};
        result[0] = UINT64_C(0x6ab930c512fd87e1);
        result[13] = UINT64_C(0x91c4237fa06de85b);
        if (header[3]) {
            if (header[2] < 256) return 64;
            uint64_t words[32];
            memcpy(words, packet, sizeof words);
            fields[0] = UINT64_C(0x00313042464c4a57); fields[1] = sizeof fields;
            fields[2] = header[0]; fields[3] = words[12]; fields[4] = words[13]; fields[5] = words[14];
            fields[6] = words[3]; fields[7] = words[4];
            const unsigned count = header[0] == 1 ? 4u : 3u;
            for (unsigned i = 0; i < count; ++i) {
                uint64_t offset = words[16 + 2 * i], bytes = words[17 + 2 * i];
                if (offset > header[2] - 256 || bytes > header[2] - 256 - offset) return 64;
                fields[8 + 2 * i] = (uint64_t)(uintptr_t)(packet + 256 + offset);
                fields[9 + 2 * i] = bytes;
            }
        }
        memcpy(before, fields, sizeof before);
        void *owner = NULL;
        reply[0] = UINT64_C(0x0032304e504c4a57);
        if (header[3]) {
            reply[1] = trnm_worker_journal_append_log_borrowed_v2(path, header[1], fields, sizeof fields, result + 1, &owner);
        } else if (header[0] == 1) {
            reply[1] = trnm_worker_journal_log_append_event_v2(path, header[1], packet, header[2], result + 1, &owner);
        } else {
            reply[1] = trnm_worker_journal_log_append_progress_v2(path, header[1], packet, header[2], result + 1, &owner);
        }
        if (memcmp(path_before, path, (size_t)header[1]) || memcmp(packet_before, packet, (size_t)header[2]) ||
            memcmp(before, fields, sizeof before) || result[0] != UINT64_C(0x6ab930c512fd87e1) ||
            result[13] != UINT64_C(0x91c4237fa06de85b)) return 72;
        memcpy(reply + 2, result + 1, 96);
        const int owned = reply[1] == (UINT64_C(6) << 32) || ((reply[1] >> 32) == 9 && reply[11] == 2);
        if ((owner != NULL) != owned) return 72;
        const uint8_t *view = NULL;
        size_t length = 0;
        if (owner) {
            if (trnm_worker_journal_append_diagnostic_context_v2(owner, reply + 14) ||
                trnm_worker_journal_append_diagnostic_view_v2(owner, &view, &length)) return 72;
            reply[30] = (uint64_t)length;
        }
        if (fwrite(reply, 1, sizeof reply, stdout) != sizeof reply ||
            (length && fwrite(view, 1, length, stdout) != length) || fflush(stdout)) return 74;
        if (owner && trnm_worker_journal_append_diagnostic_release_v2(owner)) return 72;
        free(packet_before); free(packet); free(path_before); free(path);
    }
}
