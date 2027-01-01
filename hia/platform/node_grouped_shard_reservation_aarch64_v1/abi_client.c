/* Independent AAPCS64 borrowed-buffer checks. The full Node Rust tests remain
 * a separate required native qualification; this client does not replace them. */
#if !defined(__aarch64__) || !defined(__linux__) || __SIZEOF_POINTER__ != 8
#error "This client requires Linux AArch64 LP64"
#endif
#if __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error "This client requires little-endian AArch64"
#endif

#ifdef TRNM_GROUPED_FREESTANDING
typedef __UINT64_TYPE__ uint64_t;
typedef __UINT32_TYPE__ uint32_t;
typedef __UINT8_TYPE__ uint8_t;
typedef __UINTPTR_TYPE__ uintptr_t;
typedef __SIZE_TYPE__ size_t;
#define UINT64_MAX ((uint64_t)-1)
#define UINT32_MAX ((uint32_t)-1)
#define NULL ((void *)0)

static __attribute__((noreturn)) void terminate(unsigned code) {
    register uint64_t x0 __asm__("x0") = code;
    register uint64_t x8 __asm__("x8") = 93;
    __asm__ volatile("svc #0" : "+r"(x0) : "r"(x8) : "memory");
    __builtin_unreachable();
}

static void output_text(const char *text, size_t length) {
    register uint64_t x0 __asm__("x0") = 1;
    register uint64_t x1 __asm__("x1") = (uintptr_t)text;
    register uint64_t x2 __asm__("x2") = length;
    register uint64_t x8 __asm__("x8") = 64;
    __asm__ volatile("svc #0" : "+r"(x0) : "r"(x1), "r"(x2), "r"(x8) : "memory");
    if (x0 != length) terminate(90);
}

/* Actual standard memory semantics for the isolated freestanding test link.
 * None of these functions calculates a reservation or replaces HIA execution. */
void *memcpy(void *destination, const void *source, size_t count) {
    uint8_t *d = destination;
    const uint8_t *s = source;
    for (size_t i = 0; i < count; ++i) d[i] = s[i];
    return destination;
}
void *memmove(void *destination, const void *source, size_t count) {
    uint8_t *d = destination;
    const uint8_t *s = source;
    if ((uintptr_t)d <= (uintptr_t)s) {
        for (size_t i = 0; i < count; ++i) d[i] = s[i];
    } else {
        for (size_t i = count; i != 0; --i) d[i - 1] = s[i - 1];
    }
    return destination;
}
void *memset(void *destination, int value, size_t count) {
    uint8_t *d = destination;
    for (size_t i = 0; i < count; ++i) d[i] = (uint8_t)value;
    return destination;
}
__attribute__((noreturn)) void abort(void) { terminate(91); }
#else
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static void output_text(const char *text, size_t length) {
    if (fwrite(text, 1, length, stdout) != length) exit(90);
}
#endif

#ifndef TRNM_GROUPED_ENTRY
#define TRNM_GROUPED_ENTRY trnm_node_grouped_shard_reservation_hia_v1
#endif
extern uint64_t TRNM_GROUPED_ENTRY(const uint8_t *, size_t, uint8_t *, size_t,
                                   uint8_t *, size_t);

typedef struct {
    uint64_t chunks, wire, source;
    uint32_t used_attempts, limit_attempts;
    uint64_t used_input, limit_input, used_reconstruction, limit_reconstruction;
    uint64_t cache;
} Request;

static unsigned ordinary_cases, abi_cases, common_shape_cases, original_direct_abi_cases;

static void text(const char *s) {
    size_t length = 0;
    while (s[length] != 0) ++length;
    output_text(s, length);
}
static void number(unsigned value) {
    char reverse[16], digits[16];
    unsigned count = 0;
    do { reverse[count++] = (char)('0' + value % 10); value /= 10; } while (value);
    for (unsigned i = 0; i < count; ++i) digits[i] = reverse[count - 1 - i];
    output_text(digits, count);
}
static int failure(const char *reason) {
    text("{\"status\":\"FAIL\",\"reason\":\""); text(reason);
    text("\",\"ordinary_cases\":"); number(ordinary_cases);
    text(",\"abi_cases\":"); number(abi_cases); text("}\n");
    return 1;
}
static void fill(uint8_t *p, size_t count, uint8_t value) {
    for (size_t i = 0; i < count; ++i) p[i] = value;
}
static int equal(const uint8_t *a, const uint8_t *b, size_t count) {
    for (size_t i = 0; i < count; ++i) if (a[i] != b[i]) return 0;
    return 1;
}
static void little(uint8_t *p, uint64_t value, unsigned width) {
    for (unsigned i = 0; i < width; ++i) { p[i] = (uint8_t)value; value >>= 8; }
}
static void encode(uint8_t *p, const Request *q) {
    little(p, q->chunks, 8); little(p + 8, q->wire, 8); little(p + 16, q->source, 8);
    little(p + 24, q->used_attempts, 4); little(p + 28, q->limit_attempts, 4);
    little(p + 32, q->used_input, 8); little(p + 40, q->limit_input, 8);
    little(p + 48, q->used_reconstruction, 8);
    little(p + 56, q->limit_reconstruction, 8); little(p + 64, q->cache, 8);
}

/* An independent ABI test oracle for the already specified ordered arithmetic.
 * The unchanged complete Rust method is tested by the Node qualification. */
static uint64_t reference(const Request *q, uint64_t result[4]) {
    if (q->chunks > UINT32_MAX || q->chunks > UINT32_MAX / 2) return 1;
    uint64_t attempts = q->chunks * 2;
    if (q->used_attempts > UINT32_MAX - attempts) return 1;
    attempts += q->used_attempts;
    if (q->wire > UINT64_MAX / 2) return 1;
    uint64_t input = q->wire * 2;
    if (q->used_input > UINT64_MAX - input) return 1;
    input += q->used_input;
    if (q->wire > UINT64_MAX - q->source) return 1;
    uint64_t extent = q->wire + q->source;
    if (extent > UINT64_MAX / 2) return 1;
    uint64_t reconstruction = extent * 2;
    if (q->used_reconstruction > UINT64_MAX - reconstruction) return 1;
    reconstruction += q->used_reconstruction;
    if (attempts > q->limit_attempts || input > q->limit_input ||
        reconstruction > q->limit_reconstruction) return 2;
    result[0] = attempts; result[1] = input;
    result[2] = reconstruction; result[3] = q->cache;
    return 0;
}

static int exercise(Request q) {
    uint8_t input[104], original[104], output[96], expected[96], scratch[64];
    uint64_t values[4] = {0, 0, 0, 0};
    fill(input, sizeof input, 0xa7); encode(input + 16, &q);
    for (size_t i = 0; i < sizeof input; ++i) original[i] = input[i];
    fill(output, sizeof output, 0xa7); fill(expected, sizeof expected, 0xa7);
    fill(scratch, sizeof scratch, 0x4d);
    uint64_t wanted = reference(&q, values);
    if (wanted == 0) for (unsigned i = 0; i < 4; ++i) little(expected + 16 + 8 * i, values[i], 8);
    ++ordinary_cases;
    uint64_t actual = TRNM_GROUPED_ENTRY(input + 16, 72, output + 16, 64, scratch + 16, 32);
    if (actual != wanted) return failure("ordinary_status");
    if (!equal(input, original, sizeof input)) return failure("input_changed");
    if (!equal(output, expected, sizeof output)) return failure("output_or_refusal_changed");
    for (size_t i = 0; i < sizeof scratch; ++i)
        if (scratch[i] != 0x4d) return failure("scratch_changed");
    return 0;
}

static Request empty_request(void) {
    Request q = {0};
    q.limit_attempts = UINT32_MAX;
    q.limit_input = q.limit_reconstruction = UINT64_MAX;
    return q;
}

static int ordinary(void) {
    static const struct { Request q; uint64_t status; uint64_t words[4]; } literals[] = {
        /* exact-limits-cache */
        {{3ULL, 10ULL, 7ULL, 7ULL, 13ULL, 11ULL, 31ULL, 13ULL, 47ULL, 18446744073709551615ULL}, 0, {13ULL, 31ULL, 47ULL, 18446744073709551615ULL}},
        /* zero-charge */
        {{0ULL, 0ULL, 0ULL, 7ULL, 4294967295ULL, 11ULL, 18446744073709551615ULL, 13ULL, 18446744073709551615ULL, 18446744073709551615ULL}, 0, {7ULL, 11ULL, 13ULL, 18446744073709551615ULL}},
        /* largest-doubles */
        {{2147483647ULL, 9223372036854775807ULL, 0ULL, 0ULL, 4294967295ULL, 0ULL, 18446744073709551615ULL, 0ULL, 18446744073709551615ULL, 0ULL}, 0, {4294967294ULL, 18446744073709551614ULL, 18446744073709551614ULL, 0ULL}},
        /* zero-at-max */
        {{0ULL, 0ULL, 0ULL, 4294967295ULL, 4294967295ULL, 18446744073709551615ULL, 18446744073709551615ULL, 18446744073709551615ULL, 18446744073709551615ULL, 18446744073709551615ULL}, 0, {4294967295ULL, 18446744073709551615ULL, 18446744073709551615ULL, 18446744073709551615ULL}},
        /* chunks-usize-max */
        {{18446744073709551615ULL, 0ULL, 0ULL, 0ULL, 4294967295ULL, 0ULL, 18446744073709551615ULL, 0ULL, 18446744073709551615ULL, 0ULL}, 1, {0ULL, 0ULL, 0ULL, 0ULL}},
        /* chunks-convert-overflow */
        {{4294967296ULL, 0ULL, 0ULL, 0ULL, 4294967295ULL, 0ULL, 18446744073709551615ULL, 0ULL, 18446744073709551615ULL, 0ULL}, 1, {0ULL, 0ULL, 0ULL, 0ULL}},
        /* chunks-double-overflow */
        {{2147483648ULL, 0ULL, 0ULL, 0ULL, 4294967295ULL, 0ULL, 18446744073709551615ULL, 0ULL, 18446744073709551615ULL, 0ULL}, 1, {0ULL, 0ULL, 0ULL, 0ULL}},
        /* attempts-add-overflow */
        {{1ULL, 0ULL, 0ULL, 4294967295ULL, 4294967295ULL, 0ULL, 18446744073709551615ULL, 0ULL, 18446744073709551615ULL, 0ULL}, 1, {0ULL, 0ULL, 0ULL, 0ULL}},
        /* wire-double-overflow */
        {{0ULL, 9223372036854775808ULL, 0ULL, 0ULL, 4294967295ULL, 0ULL, 18446744073709551615ULL, 0ULL, 18446744073709551615ULL, 0ULL}, 1, {0ULL, 0ULL, 0ULL, 0ULL}},
        /* input-add-overflow */
        {{0ULL, 1ULL, 0ULL, 0ULL, 4294967295ULL, 18446744073709551615ULL, 18446744073709551615ULL, 0ULL, 18446744073709551615ULL, 0ULL}, 1, {0ULL, 0ULL, 0ULL, 0ULL}},
        /* wire-source-overflow */
        {{0ULL, 1ULL, 18446744073709551615ULL, 0ULL, 4294967295ULL, 0ULL, 18446744073709551615ULL, 0ULL, 18446744073709551615ULL, 0ULL}, 1, {0ULL, 0ULL, 0ULL, 0ULL}},
        /* reconstruction-double-overflow */
        {{0ULL, 1ULL, 9223372036854775807ULL, 0ULL, 4294967295ULL, 0ULL, 18446744073709551615ULL, 0ULL, 18446744073709551615ULL, 0ULL}, 1, {0ULL, 0ULL, 0ULL, 0ULL}},
        /* reconstruction-add-overflow */
        {{0ULL, 0ULL, 1ULL, 0ULL, 4294967295ULL, 0ULL, 18446744073709551615ULL, 18446744073709551615ULL, 18446744073709551615ULL, 0ULL}, 1, {0ULL, 0ULL, 0ULL, 0ULL}},
        /* late-overflow-before-attempt-limit */
        {{1ULL, 1ULL, 18446744073709551615ULL, 0ULL, 0ULL, 0ULL, 18446744073709551615ULL, 0ULL, 18446744073709551615ULL, 0ULL}, 1, {0ULL, 0ULL, 0ULL, 0ULL}},
        /* late-overflow-before-input-limit */
        {{0ULL, 1ULL, 18446744073709551615ULL, 0ULL, 4294967295ULL, 0ULL, 0ULL, 0ULL, 18446744073709551615ULL, 0ULL}, 1, {0ULL, 0ULL, 0ULL, 0ULL}},
        /* late-overflow-before-all-limits */
        {{1ULL, 1ULL, 18446744073709551615ULL, 0ULL, 0ULL, 0ULL, 0ULL, 0ULL, 0ULL, 0ULL}, 1, {0ULL, 0ULL, 0ULL, 0ULL}},
        /* attempt-limit */
        {{1ULL, 1ULL, 1ULL, 0ULL, 1ULL, 0ULL, 18446744073709551615ULL, 0ULL, 18446744073709551615ULL, 0ULL}, 2, {0ULL, 0ULL, 0ULL, 0ULL}},
        /* input-limit */
        {{1ULL, 1ULL, 1ULL, 0ULL, 4294967295ULL, 0ULL, 1ULL, 0ULL, 18446744073709551615ULL, 0ULL}, 2, {0ULL, 0ULL, 0ULL, 0ULL}},
        /* reconstruction-limit */
        {{1ULL, 1ULL, 1ULL, 0ULL, 4294967295ULL, 0ULL, 18446744073709551615ULL, 0ULL, 3ULL, 0ULL}, 2, {0ULL, 0ULL, 0ULL, 0ULL}},
        /* prior-attempt-limit */
        {{0ULL, 0ULL, 0ULL, 1ULL, 0ULL, 0ULL, 18446744073709551615ULL, 0ULL, 18446744073709551615ULL, 99ULL}, 2, {0ULL, 0ULL, 0ULL, 0ULL}},
        /* prior-input-limit */
        {{0ULL, 0ULL, 0ULL, 0ULL, 4294967295ULL, 1ULL, 0ULL, 0ULL, 18446744073709551615ULL, 99ULL}, 2, {0ULL, 0ULL, 0ULL, 0ULL}},
        /* prior-reconstruction-limit */
        {{0ULL, 0ULL, 0ULL, 0ULL, 4294967295ULL, 0ULL, 18446744073709551615ULL, 1ULL, 0ULL, 99ULL}, 2, {0ULL, 0ULL, 0ULL, 0ULL}},
        /* last-unit-prior */
        {{2147483647ULL, 9223372036854775807ULL, 0ULL, 1ULL, 4294967295ULL, 1ULL, 18446744073709551615ULL, 1ULL, 18446744073709551615ULL, 123ULL}, 0, {4294967295ULL, 18446744073709551615ULL, 18446744073709551615ULL, 123ULL}},
    };
    Request q;
    for (unsigned i = 0; i < 23; ++i) {
        uint64_t values[4] = {0, 0, 0, 0};
        uint64_t status = reference(&literals[i].q, values);
        if (status != literals[i].status) return failure("literal_oracle_status");
        if (status == 0) for (unsigned j = 0; j < 4; ++j)
            if (values[j] != literals[i].words[j]) return failure("literal_oracle_value");
        if (exercise(literals[i].q)) return 1;
    }
    const uint64_t chunks[] = {0, 1, 4, UINT32_MAX / 2, UINT32_MAX};
    const uint64_t wires[] = {0, 1, 8, UINT64_MAX / 2, UINT64_MAX};
    const uint64_t sources[] = {0, 1, 16, UINT64_MAX / 2, UINT64_MAX};
    for (unsigned used = 0; used < 3; ++used)
        for (unsigned limits = 0; limits < 2; ++limits)
            for (unsigned a = 0; a < 5; ++a)
                for (unsigned b = 0; b < 5; ++b)
                    for (unsigned c = 0; c < 5; ++c) {
                        q = empty_request();
                        if (used == 1) { q.used_attempts = 5; q.used_input = 9; q.used_reconstruction = 17; q.cache = 123; }
                        if (used == 2) { q.used_attempts = UINT32_MAX - 1; q.used_input = UINT64_MAX - 1; q.used_reconstruction = UINT64_MAX - 1; q.cache = UINT64_MAX; }
                        if (limits) { q.limit_attempts = 8; q.limit_input = 32; q.limit_reconstruction = 64; }
                        q.chunks = chunks[a]; q.wire = wires[b]; q.source = sources[c];
                        if (exercise(q)) return 1;
                    }
    return ordinary_cases == 773 ? 0 : failure("ordinary_case_count");
}


/* The exact nine live-buffer shapes shared by the original two x64 backends. */
static int common_shapes(void) {
    for (unsigned test = 0; test < 9; ++test) {
        uint8_t input[160], original[160], output[160], expected[160], scratch[160];
        Request q = {3, 10, 7, 7, 13, 11, 31, 13, 47, UINT64_MAX};
        size_t il = 72, ol = 64, sl = 32;
        uint64_t wanted = 0, values[4] = {13, 31, 47, UINT64_MAX};
        switch (test) {
            case 0: il = 0; wanted = 102; break;
            case 1: il = 71; wanted = 102; break;
            case 2: il = 73; wanted = 102; break;
            case 3: ol = 0; wanted = 102; break;
            case 4: ol = 31; wanted = 102; break;
            case 5: ol = 32; break;
            case 6: sl = 0; break;
            case 7: sl = 1; break;
            case 8: sl = 63; break;
            default: return failure("unexpected_common_shape");
        }
        fill(input, sizeof input, 0xa7); encode(input + 16, &q);
        for (size_t i = 0; i < sizeof input; ++i) original[i] = input[i];
        fill(output, sizeof output, 0xa7); fill(expected, sizeof expected, 0xa7);
        fill(scratch, sizeof scratch, 0x4d);
        if (wanted == 0) for (unsigned i = 0; i < 4; ++i) little(expected + 16 + 8 * i, values[i], 8);
        ++common_shape_cases;
        uint64_t status = TRNM_GROUPED_ENTRY(input + 16, il, output + 16, ol, scratch + 16, sl);
        if (status != wanted || !equal(input, original, sizeof input) || !equal(output, expected, sizeof output))
            return failure("original_common_shape");
        for (size_t i = 0; i < sizeof scratch; ++i) if (scratch[i] != 0x4d) return failure("common_shape_scratch");
    }
    return common_shape_cases == 9 ? 0 : failure("common_shape_count");
}

/* The original five numeric wrapper cases, now exercised by AAPCS64 too. */
static int original_direct_guards(void) {
    for (unsigned test = 0; test < 5; ++test) {
        uint8_t a[160], b[96], c[64];
        fill(a, sizeof a, 0xa7); fill(b, sizeof b, 0xb6); fill(c, sizeof c, 0xc5);
        const uint8_t *input = a;
        uint8_t *output = b, *scratch = c;
        size_t il = 72, ol = 64, sl = 32;
        uint64_t wanted = 0;
        switch (test) {
            case 0: il = (1U << 20) + 1; wanted = (uint64_t)1 << 32; break;
            case 1: input = NULL; wanted = (uint64_t)2 << 32; break;
            case 2: input = (const uint8_t *)(uintptr_t)(UINT64_MAX - 31); wanted = (uint64_t)3 << 32; break;
            case 3: output = a + 16; wanted = (uint64_t)4 << 32; break;
            case 4: scratch = b + 8; wanted = (uint64_t)4 << 32; break;
            default: return failure("unexpected_original_direct_guard");
        }
        ++original_direct_abi_cases;
        uint64_t status = TRNM_GROUPED_ENTRY(input, il, output, ol, scratch, sl);
        if (status != wanted) return failure("original_direct_guard_status");
        for (size_t i = 0; i < sizeof a; ++i) if (a[i] != 0xa7) return failure("original_direct_input");
        for (size_t i = 0; i < sizeof b; ++i) if (b[i] != 0xb6) return failure("original_direct_output");
        for (size_t i = 0; i < sizeof c; ++i) if (c[i] != 0xc5) return failure("original_direct_scratch");
    }
    return original_direct_abi_cases == 5 ? 0 : failure("original_direct_guard_count");
}

static int borrowed_abi(void) {
    for (unsigned test = 0; test < 18; ++test) {
        uint8_t arena[256], expected[256];
        fill(arena, sizeof arena, 0xa7); fill(arena + 16, 72, 0);
        for (size_t i = 0; i < sizeof arena; ++i) expected[i] = arena[i];
        const uint8_t *input = arena + 16;
        uint8_t *output = arena + 112, *scratch = arena + 176;
        size_t input_length = 72, output_length = 64, scratch_length = 32;
        uint64_t wanted = 0;
        switch (test) {
            case 0: input_length = 71; wanted = 102; break;
            case 1: input_length = 73; wanted = 102; break;
            case 2: output_length = 31; wanted = 102; break;
            case 3: input = NULL; wanted = (uint64_t)2 << 32; break;
            case 4: output = NULL; wanted = (uint64_t)2 << 32; break;
            case 5: scratch = NULL; scratch_length = 1; wanted = (uint64_t)2 << 32; break;
            case 6: input_length = (1U << 20) + 1; wanted = (uint64_t)1 << 32; break;
            case 7: output_length = (1U << 20) + 1; wanted = (uint64_t)1 << 32; break;
            case 8: scratch_length = (1U << 20) + 1; wanted = (uint64_t)1 << 32; break;
            case 9: input = (const uint8_t *)(uintptr_t)(UINT64_MAX - 7); wanted = (uint64_t)3 << 32; break;
            case 10: output = (uint8_t *)(uintptr_t)(UINT64_MAX - 7); wanted = (uint64_t)3 << 32; break;
            case 11: scratch = (uint8_t *)(uintptr_t)(UINT64_MAX - 7); wanted = (uint64_t)3 << 32; break;
            case 12: output = arena + 16; wanted = (uint64_t)4 << 32; break;
            case 13: scratch = output; wanted = (uint64_t)4 << 32; break;
            case 14: scratch = arena + 16; wanted = (uint64_t)4 << 32; break;
            case 15: input = NULL; input_length = 0; wanted = 102; break;
            case 16: scratch = NULL; scratch_length = 0; break;
            case 17: output = arena + 88; output_length = 32; scratch = arena + 120; break;
            default: return failure("unexpected_abi_case");
        }
        if (wanted == 0) fill(expected + (output - arena), 32, 0);
        ++abi_cases;
        uint64_t actual = TRNM_GROUPED_ENTRY(input, input_length, output, output_length, scratch, scratch_length);
        if (actual != wanted) return failure("borrowed_status");
        if (!equal(arena, expected, sizeof arena)) return failure("borrowed_memory_changed");
    }
    return abi_cases == 18 ? 0 : failure("abi_case_count");
}

static int run_checks(void) {
    if (ordinary() || common_shapes() || original_direct_guards() || borrowed_abi()) return 1;
    text("{\"status\":\"PASS\",\"ordinary_cases\":"); number(ordinary_cases);
    text(",\"common_shape_cases\":"); number(common_shape_cases);
    text(",\"original_direct_abi_cases\":"); number(original_direct_abi_cases);
    text(",\"additional_abi_cases\":"); number(abi_cases);
    text(",\"total_cases\":"); number(ordinary_cases + common_shape_cases + original_direct_abi_cases + abi_cases);
    text(",\"input_bytes\":72,\"output_bytes\":32,\"original_node_methods_executed\":false}\n");
    return 0;
}

#ifdef TRNM_GROUPED_FREESTANDING
__attribute__((noreturn)) void _start(void) { terminate((unsigned)run_checks()); }
#else
int main(void) { return run_checks(); }
#endif
