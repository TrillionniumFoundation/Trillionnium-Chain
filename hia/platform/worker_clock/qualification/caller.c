#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "worker_clock.h"
#ifdef __cplusplus
extern "C" {
#endif
void trnm_clock_fixture_set(uint64_t, int64_t, int64_t, int);
uint64_t trnm_clock_fixture_calls(void);
#ifdef __cplusplus
}
#endif

int main(void) {
    uint64_t request[4], response[10];
    for (;;) {
        size_t got = fread(request, 1, sizeof request, stdin);
        if (got == 0 && feof(stdin)) break;
        if (got != sizeof request) return 21;
        unsigned char owned[80];
        memset(owned, 0xa7, sizeof owned);
        trnm_clock_fixture_set(request[0], (int64_t)request[1], (int64_t)request[2], (int)request[3]);
        response[0] = trnm_worker_now_ms_v1(request[0] == 3 ? NULL : owned + 8);
        response[1] = trnm_clock_fixture_calls();
        for (size_t i = 0; i < 8; i++) {
            if (owned[i] != 0xa7 || owned[72 + i] != 0xa7) return 22;
        }
        memcpy(response + 2, owned + 8, 64);
        if (fwrite(response, 1, sizeof response, stdout) != sizeof response) return 23;
    }
    return fflush(stdout) == 0 ? 0 : 24;
}
