/* Ordinary C caller: typed inputs and public observations, no release policy. */
#include "pq_release_rotation.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
_Static_assert(sizeof(trnm_pq_rotation_event) == 56, "event ABI");
_Static_assert(sizeof(trnm_pq_transition_signature) == 48, "signature ABI");
_Static_assert(sizeof(trnm_pq_rotation_result) == 16, "result ABI");
_Static_assert(sizeof(trnm_pq_rotation_view) == 16, "view ABI");
static unsigned char *blob(FILE *stream, uint64_t *size) {
    assert(fread(size, 8, 1, stream) == 1 && *size < 200000);
    unsigned char *value = malloc((size_t)*size);
    assert(value && fread(value, 1, (size_t)*size, stream) == *size);
    return value;
}
static uint64_t signatures(FILE *stream, trnm_pq_transition_signature rows[16],
                           unsigned char storage[16][3309]) {
    uint64_t count;
    assert(fread(&count, 8, 1, stream) == 1 && count > 0 && count <= 16);
    for (uint64_t index = 0; index < count; ++index) {
        assert(fread(rows[index].key_id, 1, 32, stream) == 32);
        assert(fread(storage[index], 1, 3309, stream) == 3309);
        rows[index].signature = storage[index];
        rows[index].signature_size = 3309;
    }
    return count;
}
static void equal_view(trnm_pq_rotation_view view, const unsigned char expected[32]) {
    assert(view.size == 32 && view.data && !memcmp(view.data, expected, 32));
}
int main(int argc, char **argv) {
    assert(argc == 2);
    FILE *stream = fopen(argv[1], "rb");
    assert(stream);
    uint64_t initial_size, next_size;
    unsigned char *initial_bytes = blob(stream, &initial_size);
    unsigned char pin[32], metadata[184], checkpoint[32], root_digest[32], content[32];
    assert(fread(pin, 1, 32, stream) == 32 && fread(metadata, 1, 184, stream) == 184);
    trnm_pq_transition_signature publication[16], old[16], next[16];
    unsigned char publication_bytes[16][3309], old_bytes[16][3309], next_bytes[16][3309];
    uint64_t publication_count = signatures(stream, publication, publication_bytes);
    unsigned char *next_root_bytes = blob(stream, &next_size);
    uint64_t old_count = signatures(stream, old, old_bytes);
    uint64_t next_count = signatures(stream, next, next_bytes);
    assert(fread(checkpoint, 1, 32, stream) == 32);
    assert(fread(root_digest, 1, 32, stream) == 32);
    assert(fread(content, 1, 32, stream) == 32 && fgetc(stream) == EOF && fclose(stream) == 0);
    trnm_pq_release_result initial = trnm_pq_release_root_from_rlr1(initial_bytes, initial_size);
    trnm_pq_release_result successor = trnm_pq_release_root_from_rlr1(next_root_bytes, next_size);
    assert(!initial.status && trnm_pq_release_kind(initial.value) == TRNM_RELEASE_ROOT);
    assert(!successor.status && trnm_pq_release_kind(successor.value) == TRNM_RELEASE_ROOT);
    trnm_pq_transition_result candidate = trnm_pq_transition_metadata_from_rlm1(metadata, sizeof(metadata));
    assert(!candidate.status && trnm_pq_transition_kind(candidate.value) == TRNM_TRANSITION_METADATA);
    memset(initial_bytes, 0, (size_t)initial_size);
    memset(next_root_bytes, 0, (size_t)next_size);
    memset(metadata, 0, sizeof(metadata));
    free(initial_bytes);
    free(next_root_bytes);
    trnm_pq_rotation_result owner = trnm_pq_rotation_bootstrap_pinned(initial.value, pin, 10);
    assert(!owner.status && trnm_pq_rotation_kind(owner.value) == TRNM_ROTATION_AUTHORITY);
    trnm_pq_transition_result published = trnm_pq_rotation_accept(owner.value, candidate.value,
                                                                publication, publication_count, 20);
    assert(!published.status && trnm_pq_transition_kind(published.value) == TRNM_TRANSITION_VERIFIED);
    assert(!trnm_pq_transition_drop(published.value));
    trnm_pq_rotation_result rotated = trnm_pq_rotation_rotate_root(owner.value, successor.value,
                                                                  old, old_count, next, next_count, 20);
    assert(!rotated.status && trnm_pq_rotation_kind(rotated.value) == TRNM_ROTATION_CHECKPOINT);
    equal_view(trnm_pq_rotation_bytes(rotated.value), checkpoint);
    trnm_pq_rotation_event events[2] = {
        {TRNM_ROTATION_EVENT_RELEASE, 20, candidate.value, publication, publication_count, NULL, 0},
        {TRNM_ROTATION_EVENT_ROOT, 20, successor.value, old, old_count, next, next_count}
    };
    trnm_pq_rotation_result recovered = trnm_pq_rotation_recover_pinned(initial.value, pin, 10,
                                                                       events, 2, checkpoint);
    assert(!recovered.status && trnm_pq_rotation_kind(recovered.value) == TRNM_ROTATION_AUTHORITY);
    unsigned char wrong_pin[32] = {0};
    trnm_pq_rotation_result rejected = trnm_pq_rotation_recover_pinned(initial.value, pin, 10,
                                                                      events, 2, wrong_pin);
    assert(!rejected.status && trnm_pq_rotation_kind(rejected.value) == TRNM_ROTATION_ERROR);
    assert(trnm_pq_rotation_error_code(rejected.value) == 12);
    trnm_pq_rotation_result display = trnm_pq_rotation_error_display(rejected.value);
    assert(!display.status && trnm_pq_rotation_kind(display.value) == TRNM_ROTATION_ERROR_TEXT);
    assert(!trnm_pq_rotation_drop(rejected.value));
    assert(!trnm_pq_release_drop(initial.value) && !trnm_pq_release_drop(successor.value));
    assert(!trnm_pq_transition_drop(candidate.value));
    memset(pin, 0, sizeof(pin));
    memset(publication_bytes, 0, sizeof(publication_bytes));
    memset(old_bytes, 0, sizeof(old_bytes));
    memset(next_bytes, 0, sizeof(next_bytes));
    memset(events, 0, sizeof(events));
    assert(trnm_pq_rotation_authority_root_generation(owner.value) == 2);
    assert(trnm_pq_rotation_authority_role_version(owner.value, 2) == 1);
    equal_view(trnm_pq_rotation_authority_checkpoint(owner.value), checkpoint);
    equal_view(trnm_pq_rotation_authority_root_digest(owner.value), root_digest);
    equal_view(trnm_pq_rotation_authority_current_content(owner.value, 2), content);
    equal_view(trnm_pq_rotation_authority_checkpoint(recovered.value), checkpoint);
    equal_view(trnm_pq_rotation_authority_root_digest(recovered.value), root_digest);
    assert(trnm_pq_rotation_authority_root_generation(recovered.value) == 2);
    assert(trnm_pq_rotation_authority_role_version(recovered.value, 2) == 1);
    trnm_pq_transition_result stale = trnm_pq_rotation_check_current(recovered.value, 2, content, checkpoint, 20);
    assert(!stale.status && trnm_pq_transition_kind(stale.value) == TRNM_TRANSITION_ERROR);
    assert(trnm_pq_transition_error_code(stale.value) == 11);
    assert(!trnm_pq_transition_drop(stale.value));
    assert(!trnm_pq_rotation_drop(owner.value) && !trnm_pq_rotation_drop(recovered.value));
    equal_view(trnm_pq_rotation_bytes(rotated.value), checkpoint);
    const char expected[] = "PQ release rejected: CheckpointConflict";
    trnm_pq_rotation_view text = trnm_pq_rotation_bytes(display.value);
    assert(text.size == sizeof(expected) - 1 && !memcmp(text.data, expected, text.size));
    assert(!trnm_pq_rotation_drop(display.value) && !trnm_pq_rotation_drop(rotated.value));
    puts("C rotation and recovery ownership PASS");
    return 0;
}
