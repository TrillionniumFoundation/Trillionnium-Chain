#include "hia/platform/pq_release_owner/pq_release_owner.h"
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

_Static_assert(sizeof(trnm_pq_release_result) == 16, "SysV result size");
_Static_assert(offsetof(trnm_pq_release_result, value) == 8, "SysV result fields");
_Static_assert(sizeof(trnm_pq_release_view) == 16, "SysV view size");

static trnm_pq_release_value *owned(trnm_pq_release_result result, uint64_t kind) {
    assert(result.status == 0 && result.value != NULL);
    assert(trnm_pq_release_kind(result.value) == kind);
    return result.value;
}
static unsigned char *read_file(const char *name, size_t *size) {
    FILE *file = fopen(name, "rb");
    assert(file != NULL && fseek(file, 0, SEEK_END) == 0);
    const long length = ftell(file);
    assert(length > 0 && fseek(file, 0, SEEK_SET) == 0);
    *size = (size_t)length;
    unsigned char *bytes = malloc(*size);
    assert(bytes != NULL && fread(bytes, 1, *size, file) == *size);
    assert(fclose(file) == 0);
    return bytes;
}
static void same(trnm_pq_release_view actual, const unsigned char *expected, size_t size) {
    assert(actual.size == size && actual.data != NULL);
    assert(memcmp(actual.data, expected, size) == 0);
}
int main(int argc, char **argv) {
    assert(argc == 6);
    size_t root_size, pin_size, message_size, first_size, second_size;
    unsigned char *raw = read_file(argv[1], &root_size);
    unsigned char *pin = read_file(argv[2], &pin_size);
    unsigned char *message = read_file(argv[3], &message_size);
    unsigned char *first = read_file(argv[4], &first_size);
    unsigned char *second = read_file(argv[5], &second_size);
    assert(pin_size == 32 && message_size == 94 && first_size == 32 && second_size == 32);
    unsigned char *expected = malloc(root_size);
    assert(expected != NULL);
    memcpy(expected, raw, root_size);
    trnm_pq_release_value *root = owned(
        trnm_pq_release_root_from_rlr1(raw, root_size), TRNM_RELEASE_ROOT);
    memset(raw, 0xa5, root_size);
    free(raw);
    same(trnm_pq_release_root_rlr1(root), expected, root_size);
    trnm_pq_release_view borrowed = trnm_pq_release_root_rlr1(root);
    trnm_pq_release_value *clone = owned(
        trnm_pq_release_root_from_rlr1(borrowed.data, borrowed.size), TRNM_RELEASE_ROOT);
    assert(clone != root);
    trnm_pq_release_value *material = owned(
        trnm_pq_release_initial_prepare_pinned(root, pin, 10), TRNM_RELEASE_INITIAL_MATERIAL);
    assert(trnm_pq_release_initial_matches_root(material, clone, pin) == 1);
    trnm_pq_release_value *a = owned(
        trnm_pq_release_bootstrap_pinned(clone, pin, 10), TRNM_RELEASE_INITIAL_AUTHORITY);
    trnm_pq_release_value *b = owned(
        trnm_pq_release_bootstrap_pinned_with_material(clone, pin, 21, material),
        TRNM_RELEASE_INITIAL_AUTHORITY);
    trnm_pq_release_value *m = owned(
        trnm_pq_release_root_signing_message(root), TRNM_RELEASE_ROOT_MESSAGE);
    trnm_pq_release_value *d = owned(
        trnm_pq_release_root_digest(root), TRNM_RELEASE_ROOT_DIGEST);
    unsigned char bad_pin[32] = {0};
    trnm_pq_release_value *error = owned(
        trnm_pq_release_initial_prepare_pinned(clone, bad_pin, 10), TRNM_RELEASE_ERROR);
    assert(trnm_pq_release_error_code(error) == 6);
    trnm_pq_release_value *text1 = owned(
        trnm_pq_release_error_display(error), TRNM_RELEASE_ERROR_TEXT);
    trnm_pq_release_value *text2 = owned(
        trnm_pq_release_error_display(error), TRNM_RELEASE_ERROR_TEXT);
    assert(text1 != text2);
    assert(trnm_pq_release_drop(text1) == 0 && trnm_pq_release_drop(error) == 0);
    assert(trnm_pq_release_drop(material) == 0 && trnm_pq_release_drop(root) == 0);
    assert(trnm_pq_release_drop(clone) == 0);
    same(trnm_pq_release_message_bytes(m), message, message_size);
    same(trnm_pq_release_digest_bytes(d), pin, pin_size);
    same(trnm_pq_release_authority_root_digest(a), pin, pin_size);
    same(trnm_pq_release_authority_root_digest(b), pin, pin_size);
    same(trnm_pq_release_authority_checkpoint(a), first, first_size);
    same(trnm_pq_release_authority_checkpoint(b), second, second_size);
    const unsigned char text[] = "PQ release rejected: RootPin";
    same(trnm_pq_release_text_bytes(text2), text, sizeof text - 1);
    for (uint64_t role = 1; role <= 4; ++role) {
        assert(trnm_pq_release_authority_role_version(a, role) == 0);
        assert(trnm_pq_release_authority_current_content(b, role).size == 0);
    }
    assert(trnm_pq_release_authority_root_generation(a) == 1);
    assert(trnm_pq_release_authority_root_generation(b) == 1);
    assert(trnm_pq_release_drop(a) == 0 && trnm_pq_release_drop(b) == 0);
    assert(trnm_pq_release_drop(m) == 0 && trnm_pq_release_drop(d) == 0);
    assert(trnm_pq_release_drop(text2) == 0 && trnm_pq_release_drop(NULL) == 0);
    free(expected); free(pin); free(message); free(first); free(second);
    puts("normal_release_c_abi_lifetimes=PASS");
    return 0;
}
