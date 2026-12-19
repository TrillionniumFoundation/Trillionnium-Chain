/* Ordinary qualification transport only: no record/JSON/filesystem policy. */
#include "worker_journal_ack_append.h"
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef __cplusplus
extern "C" {
#endif
void trnm_clock_fixture_set(uint64_t, int64_t, int64_t, int);
uint64_t trnm_clock_fixture_calls(void);
#ifdef __cplusplus
}
#endif

static int read_all(void *p, size_t n) {
    return fread(p, 1, n, stdin) == n;
}
int main(int argc, char **argv) {
    (void)argv;
    if (argc != 1) return 64;
    unsigned char value = 0, probe[160], before_probe[160];
    memset(probe, 0xa7, sizeof(probe)); memcpy(before_probe, probe, sizeof(probe));
    trnm_clock_fixture_set(2, 0, 0, 5);
    const uint64_t abi = (UINT64_C(4) << 32) | 1;
    if (trnm_worker_journal_append_ack_v1(NULL, 1, &value, 0, probe) != abi ||
        trnm_worker_journal_append_ack_v1(&value, 0, NULL, 1, probe) != abi ||
        trnm_worker_journal_append_ack_v1(&value, UINT64_MAX, &value, 0, probe) != abi ||
        trnm_worker_journal_append_ack_v1(&value, 0, &value, 0, NULL) != abi ||
        memcmp(probe, before_probe, sizeof(probe)) || trnm_clock_fixture_calls() != 0) return 74;
    for (;;) {
        uint64_t header[6];
        unsigned char *raw = (unsigned char *)header;
        int first = getchar();
        if (first == EOF) return ferror(stdin) ? 64 : 0;
        raw[0] = (unsigned char)first;
        if (!read_all(raw + 1, sizeof(header) - 1)) return 64;
        if (header[0] > 2) return 64;
        if (header[4] > INT64_MAX || header[5] > INT64_MAX ||
            header[4] >= (uint64_t)INT64_MAX - header[5]) return 71;
        size_t n = (size_t)(header[4] + header[5]);
        unsigned char *input = (unsigned char *)malloc(n ? n : 1);
        unsigned char *before = (unsigned char *)malloc(n ? n : 1);
        if (!input || !before) { free(input); free(before); return 71; }
        if (!read_all(input, n)) { free(input); free(before); return 64; }
        memcpy(before, input, n);
        struct {
            uint64_t prefix[2];
            unsigned char result[160];
            uint64_t suffix[2];
        } guarded;
        memset(&guarded, 0xa7, sizeof(guarded));
        trnm_clock_fixture_set(header[0], (int64_t)header[1], (int64_t)header[2], (int)header[3]);
        uint64_t status = trnm_worker_journal_append_ack_v1(
            input, header[4], input + header[4], header[5], guarded.result);
        uint64_t clock_calls = trnm_clock_fixture_calls();
        if (memcmp(before, input, n) || guarded.prefix[0] != UINT64_C(0xa7a7a7a7a7a7a7a7) ||
            guarded.prefix[1] != guarded.prefix[0] || guarded.suffix[0] != guarded.prefix[0] ||
            guarded.suffix[1] != guarded.prefix[0]) { free(input); free(before); return 72; }
        uint64_t reply[2] = {UINT64_C(0x0031304e41414a57), status};
        if (fwrite(reply, 1, sizeof(reply), stdout) != sizeof(reply) ||
            fwrite(&guarded.result, 1, sizeof(guarded.result), stdout) != sizeof(guarded.result) ||
            fwrite(&clock_calls, 1, sizeof(clock_calls), stdout) != sizeof(clock_calls) ||
            fflush(stdout)) { free(input); free(before); return 73; }
        free(input); free(before);
    }
}
