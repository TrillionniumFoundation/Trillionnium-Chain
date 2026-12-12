#include "worker_journal_ack_lookup.h"
#include <inttypes.h>
#include <stdio.h>
#include <string.h>

int main(int argc, char **argv) {
    if (argc != 2) return 64;
    trnm_worker_journal_ack_lookup_owner *owner = NULL;
    trnm_worker_journal_typed_read_error error;
    const uint8_t *view = NULL;
    uint64_t length = 0, present = 55;
    const uint8_t *path = (const uint8_t *)argv[1];
    uint64_t n = (uint64_t)strlen(argv[1]);
    if (trnm_worker_journal_ack_lookup_load_v1(path, n, &owner, &error)) return 1;
    if (!owner || error.kind != 1 || error.phase != 0) return 2;
    if (trnm_worker_journal_ack_lookup_view_v1(owner, &view, &length)) return 3;
    if (length != 40 || memcmp(view, "WJACKS01", 8)) return 4;
    if (trnm_worker_journal_ack_lookup_contains_v1(owner, UINT64_MAX, &present) || present != 1) return 5;
    if (trnm_worker_journal_ack_lookup_contains_v1(owner, 17, &present) || present != 0) return 6;
    if (trnm_worker_journal_ack_lookup_release_v1(owner)) return 7;
    if (trnm_worker_journal_ack_lookup_is_task_acked_v1(path, n, UINT64_MAX, &present, &error) || present != 1) return 8;
    puts("{\"status\":\"PASS\",\"public_calls\":6}");
    return 0;
}
