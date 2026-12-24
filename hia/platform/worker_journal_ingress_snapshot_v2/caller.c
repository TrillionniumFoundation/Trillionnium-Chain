#include "worker_journal_ingress_snapshot_v2.h"
#include <stdint.h>
#include <stdio.h>
#include <string.h>

static uint64_t word(const uint8_t *p) {
    uint64_t value = 0;
    for (unsigned i = 0; i < 8; ++i) value |= ((uint64_t)p[i]) << (8u * i);
    return value;
}

int main(int argc, char **argv) {
    if (argc != 2) return 64;
    trnm_worker_journal_ingress_snapshot_v2_owner *snapshot = NULL;
    trnm_worker_journal_ingress_diagnostic_v2_owner *diagnostic = NULL;
    trnm_worker_journal_typed_read_error error;
    memset(&error, 0xa7, sizeof error);
    uint64_t status = trnm_worker_journal_ingress_snapshot_read_v2(
        (const uint8_t *)argv[1], (uint64_t)strlen(argv[1]), &snapshot, &error, &diagnostic);
    if (status != (UINT64_C(9) << 32 | UINT64_C(43)) || snapshot != NULL || diagnostic == NULL) return 1;
    const uint8_t *view = NULL;
    uint64_t bytes = 0;
    trnm_worker_journal_ingress_diagnostic_v2_context context;
    if (trnm_worker_journal_ingress_snapshot_diagnostic_view_v2(diagnostic, &view, &bytes) != 0) return 2;
    if (trnm_worker_journal_ingress_snapshot_diagnostic_context_v2(diagnostic, &context) != 0) return 3;
    if (bytes != 293 || memcmp(view, "WJIDG002", 8) || word(view + 8) != 293
        || word(view + 16) != 1 || word(view + 24) != 5 || memcmp(view + 288, "hello", 5)) return 4;
    if (memcmp(view + 32, error.decoder_header, 256) || context.physical_line != 1
        || context.raw_offset != 0 || context.raw_length != 7 || context.raw_bytes != 8) return 5;
    uint8_t copy[5];
    memcpy(copy, view + 288, sizeof copy);
    if (trnm_worker_journal_ingress_snapshot_diagnostic_release_v2(diagnostic) != 0) return 6;
    if (memcmp(copy, "hello", sizeof copy)) return 7;
    puts("snapshot-v2 diagnostic consumer PASS");
    return 0;
}
