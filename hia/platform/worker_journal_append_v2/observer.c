#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "worker_journal_append_v2.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>

/* Ordinary qualification transport only. It neither classifies errors nor
 * performs journal I/O; all transaction behavior comes from the public ABI. */
static int exact(void *out, size_t count) {
    return count == 0 || fread(out, 1, count, stdin) == count;
}
int main(void) {
    uint64_t header[4];
    for (;;) {
        size_t first = fread(header, 1, 1, stdin);
        if (first == 0) return ferror(stdin) ? 74 : 0;
        if (!exact((unsigned char *)header + 1, sizeof(header) - 1) ||
            header[0] != 1 || header[3] != 0) return 64;
        if (header[1] > (uint64_t)PTRDIFF_MAX || header[2] > (uint64_t)PTRDIFF_MAX) return 71;
        uint8_t *path = (uint8_t *)malloc(header[1] ? (size_t)header[1] : 1);
        uint8_t *line = (uint8_t *)malloc(header[2] ? (size_t)header[2] : 1);
        if (!path || !line) return 71;
        if (!exact(path, (size_t)header[1]) || !exact(line, (size_t)header[2])) return 64;
        uint64_t reply[27] = {0};
        void *owner = NULL;
        reply[0] = UINT64_C(0x0032304e50414a57); /* WJAPN02 */
        reply[1] = trnm_worker_journal_append_v2(path, (size_t)header[1], line,
                                               (size_t)header[2], reply + 2, &owner);
        const uint8_t *view = NULL;
        size_t bytes = 0;
        if (owner) {
            if (trnm_worker_journal_append_diagnostic_context_v2(owner, reply + 10) ||
                trnm_worker_journal_append_diagnostic_view_v2(owner, &view, &bytes)) return 72;
            reply[26] = (uint64_t)bytes;
        }
        if (fwrite(reply, 1, sizeof(reply), stdout) != sizeof(reply) ||
            (bytes && fwrite(view, 1, bytes, stdout) != bytes) || fflush(stdout)) return 74;
        if (owner && trnm_worker_journal_append_diagnostic_release_v2(owner)) return 72;
        free(path);
        free(line);
    }
}
