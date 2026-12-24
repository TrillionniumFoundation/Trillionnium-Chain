#include "worker_journal_ingress_snapshot_v3.h"
#include <stdio.h>
#include <string.h>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc != 2) return 64;
    trnm_worker_journal_ingress_snapshot_v3_owner *snapshot = NULL;
    trnm_worker_journal_ingress_diagnostic_v3_owner *diagnostic = NULL;
    trnm_worker_journal_ingress_utf8_v3_owner *utf8 = NULL;
    trnm_worker_journal_typed_read_error error;
    memset(&error, 0, sizeof(error));
    uint64_t status = trnm_worker_journal_ingress_snapshot_read_v3(
        (const uint8_t *)argv[1], strlen(argv[1]), &snapshot, &error, &diagnostic, &utf8);
    if (status != (UINT64_C(6) << 32) || snapshot || diagnostic || !utf8) return 1;
    if (memcmp(&error.magic, "WJISER3\0", 8) || error.kind != 2 || error.phase != 1
        || error.utf8_valid_up_to != 3 || error.utf8_error_len != 2) return 2;
    const uint8_t *view = NULL;
    uint64_t length = 0;
    trnm_worker_journal_ingress_utf8_v3_context context;
    if (trnm_worker_journal_ingress_snapshot_utf8_view_v3(utf8, &view, &length)
        || trnm_worker_journal_ingress_snapshot_utf8_context_v3(utf8, &context)) return 3;
    const uint8_t expected[] = {0x7b, 0x7d, 0x0a, 0xe2, 0x82, 0x0a};
    if (length != sizeof(expected) || memcmp(view, expected, sizeof(expected))) return 4;
    if (context.raw_bytes != 6 || context.valid_up_to != 3 || context.error_len != 2
        || context.metadata_length != 6 || !context.read_calls
        || context.allocation_bytes < context.raw_bytes + 4096) return 5;
    if (unlink(argv[1]) || memcmp(view, expected, sizeof(expected))) return 6;
    if (trnm_worker_journal_ingress_snapshot_utf8_release_v3(utf8)) return 7;
    if (context.raw_bytes != 6 || context.valid_up_to != 3 || context.error_len != 2) return 8;
    puts("snapshot-v3 same-read UTF-8 consumer PASS");
    return 0;
}
