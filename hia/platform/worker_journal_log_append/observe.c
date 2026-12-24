/* Ordinary qualification transport only: no record/JSON/filesystem policy. */
#include "worker_journal_log_append.h"
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int read_all(void *p, size_t n) {
    return fread(p, 1, n, stdin) == n;
}
int main(int argc, char **argv) {
    (void)argv;
    if (argc != 1) return 64;
    for (;;) {
        uint64_t header[4];
        unsigned char *raw = (unsigned char *)header;
        int first = getchar();
        if (first == EOF) return ferror(stdin) ? 64 : 0;
        raw[0] = (unsigned char)first;
        if (!read_all(raw + 1, sizeof(header) - 1)) return 64;
        if ((header[0] != 1 && header[0] != 2) || header[3] != 0) return 64;
        if (header[1] > INT64_MAX || header[2] > INT64_MAX ||
            header[1] >= (uint64_t)INT64_MAX - header[2]) return 71;
        size_t n = (size_t)(header[1] + header[2]);
        unsigned char *input = (unsigned char *)malloc(n ? n : 1);
        unsigned char *before = (unsigned char *)malloc(n ? n : 1);
        if (!input || !before) { free(input); free(before); return 71; }
        if (!read_all(input, n)) { free(input); free(before); return 64; }
        memcpy(before, input, n);
        struct {
            uint64_t prefix[2];
            trnm_worker_journal_log_append_result result;
            uint64_t suffix[2];
        } guarded;
        memset(&guarded, 0xa7, sizeof(guarded));
        uint64_t status = (header[0] == 1 ? trnm_worker_journal_log_append_event_v1 :
                           trnm_worker_journal_log_append_progress_v1)(
            input, header[1], input + header[1], header[2], &guarded.result);
        if (memcmp(before, input, n) || guarded.prefix[0] != UINT64_C(0xa7a7a7a7a7a7a7a7) ||
            guarded.prefix[1] != guarded.prefix[0] || guarded.suffix[0] != guarded.prefix[0] ||
            guarded.suffix[1] != guarded.prefix[0]) { free(input); free(before); return 72; }
        uint64_t reply[2] = {UINT64_C(0x0031304e504c4a57), status};
        if (fwrite(reply, 1, sizeof(reply), stdout) != sizeof(reply) ||
            fwrite(&guarded.result, 1, sizeof(guarded.result), stdout) != sizeof(guarded.result) ||
            fflush(stdout)) { free(input); free(before); return 73; }
        free(input); free(before);
    }
}
