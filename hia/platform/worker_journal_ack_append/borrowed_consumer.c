/* Actual static-archive consumer of the borrowed Ack entry. Expected strings
 * below are observations only; the native owner constructs every DTO and JSON
 * byte. The optional clock fixture is qualification-only, never a runtime
 * component of the four ordinary consumers. */
#ifndef _GNU_SOURCE
#define _GNU_SOURCE 1
#endif
#include "worker_journal_ack_append.h"
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#define FIELDS_MAGIC UINT64_C(0x0031304246414a57)
#define RESULT_MAGIC UINT64_C(0x0031304f41414a57)
#define CLOCK_MAGIC UINT64_C(0x3130524b4c435757)
#define APPEND_MAGIC UINT64_C(0x0031305050414a57)
#define CANARY UINT64_C(0xa7a7a7a7a7a7a7a7)
#define REFUSAL ((UINT64_C(4) << 32) | 1)

#ifdef TRNM_BORROWED_CLOCK_FIXTURE
#ifdef __cplusplus
extern "C" {
#endif
void trnm_clock_fixture_set(uint64_t, int64_t, int64_t, int);
uint64_t trnm_clock_fixture_calls(void);
#ifdef __cplusplus
}
#endif
#endif

struct inputs {
    uint64_t prefix[2];
    unsigned char path[4096];
    uint64_t fields[18];
    unsigned char payload[1024];
    uint64_t suffix[2];
};

struct result {
    uint64_t prefix[2];
    uint64_t words[20];
    uint64_t suffix[2];
};

static unsigned successful_appends, abi_refusals;

static void require(int ok, const char *message) {
    if (!ok) {
        fprintf(stderr, "%s\n", message);
        exit(74);
    }
}

static void field(struct inputs *input, size_t index, uint64_t present,
                  const unsigned char *bytes, uint64_t length) {
    require(index < 5, "borrowed field index");
    input->fields[3 + index * 3] = present;
    input->fields[4 + index * 3] = (uint64_t)(uintptr_t)bytes;
    input->fields[5 + index * 3] = length;
}

static void initialize(struct inputs *input, const char *directory,
                       const char *name, uint64_t task) {
    memset(input, 0xa7, sizeof(*input));
    int n = snprintf((char *)input->path, sizeof(input->path), "%s/%s", directory, name);
    require(n > 0 && (size_t)n < sizeof(input->path), "owned borrowed path extent");
    memset(input->fields, 0, sizeof(input->fields));
    input->fields[0] = FIELDS_MAGIC;
    input->fields[1] = sizeof(input->fields);
    input->fields[2] = task;
    memcpy(input->payload, "accepted", 8);
    memcpy(input->payload + 16, "present", 7);
    field(input, 0, 1, input->payload, 8);
}

static uint64_t milliseconds(void) {
    struct timespec value;
    require(clock_gettime(CLOCK_REALTIME, &value) == 0 && value.tv_sec >= 0,
            "ordinary borrowed caller real clock");
    require((uint64_t)value.tv_sec <= UINT64_MAX / 1000, "caller clock observation extent");
    return (uint64_t)value.tv_sec * 1000 + (uint64_t)value.tv_nsec / 1000000;
}

static void canaries(const struct result *output) {
    require(output->prefix[0] == CANARY && output->prefix[1] == CANARY &&
            output->suffix[0] == CANARY && output->suffix[1] == CANARY,
            "borrowed owner changed output canaries");
}

static void clock_result(const uint64_t words[20], uint64_t lower, uint64_t upper) {
    require(words[0] == RESULT_MAGIC && words[4] == CLOCK_MAGIC &&
            words[5] == 3 && words[6] == 0 && words[10] == 0 && words[11] == 0 &&
            words[9] >= lower && words[9] <= upper,
            "borrowed result does not contain the actual successful clock");
}

static void observation(const char *name, uint64_t status, const uint64_t words[20]) {
    printf("{\"kind\":\"operation\",\"case\":\"%s\",\"status\":%" PRIu64 ",\"result\":[", name, status);
    for (size_t i = 0; i < 20; ++i) printf("%s%" PRIu64, i ? "," : "", words[i]);
    puts("],\"input_preserved\":true,\"result_canaries\":true}");
}

static uint64_t invoke(const char *name, struct inputs *input,
                       const unsigned char *path, uint64_t path_bytes,
                       struct result *output) {
    unsigned char before[sizeof(*input)];
    memcpy(before, input, sizeof(before));
    memset(output, 0xa7, sizeof(*output));
    uint64_t lower = milliseconds();
    uint64_t status = trnm_worker_journal_append_ack_borrowed_v1(
        path, path_bytes, input->fields, sizeof(input->fields), (unsigned char *)output->words);
    uint64_t upper = milliseconds();
    require(!memcmp(before, input, sizeof(before)), "borrowed owner changed any input/canary byte");
    canaries(output);
    clock_result(output->words, lower, upper);
    observation(name, status, output->words);
    return status;
}

static void read_exact(const char *path, const unsigned char *expected, size_t count) {
    unsigned char actual[65536];
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    require(fd >= 0 && count < sizeof(actual), "open complete borrowed consumer result");
    size_t used = 0;
    for (;;) {
        ssize_t n = read(fd, actual + used, sizeof(actual) - used);
        if (n < 0 && errno == EINTR) continue;
        require(n >= 0, "read complete borrowed consumer result");
        if (!n) break;
        used += (size_t)n;
        require(used < sizeof(actual), "borrowed result exceeded bounded observation storage");
    }
    require(close(fd) == 0 && used == count && !memcmp(actual, expected, count),
            "complete borrowed output bytes differ");
}

static void unlocked(const char *path) {
    struct stat metadata;
    require(stat(path, &metadata) == 0 && S_ISREG(metadata.st_mode) &&
            (metadata.st_mode & 0777) == 0600 && metadata.st_uid == getuid() && metadata.st_nlink == 1,
            "borrowed output metadata differs");
    int fd = open(path, O_RDWR | O_CLOEXEC);
    require(fd >= 0 && flock(fd, LOCK_EX | LOCK_NB) == 0, "borrowed owner retained its advisory lock");
    require(flock(fd, LOCK_UN) == 0 && close(fd) == 0, "release borrowed observation lock");
}

static void expected_line(unsigned char expected[65536], size_t *used, uint64_t task,
                          const uint64_t result[20], const char *json[5]) {
    require(result[1] == 3 && result[3] == 0 && result[12] == APPEND_MAGIC,
            "successful borrowed append phase differs");
    for (size_t i = 13; i < 20; ++i) require(result[i] == 0, "successful append diagnostic is not zero");
    int n = snprintf((char *)expected + *used, 65536 - *used,
        "{\"ts_unix_ms\":%" PRIu64 ",\"task_id\":%" PRIu64
        ",\"status\":%s,\"commit_tx_hash\":%s,\"reveal_tx_hash\":%s,\"reason_code\":%s,\"run_id\":%s}\n",
        result[9], task, json[0], json[1], json[2], json[3], json[4]);
    require(n > 0 && (size_t)n < 65536 - *used && result[2] == (uint64_t)n - 1,
            "borrowed serialized extent differs");
    *used += (size_t)n;
    successful_appends++;
}

static void append(const char *name, struct inputs *input, const unsigned char *path,
                   uint64_t path_bytes, const char *actual_path, const char *json[5],
                   unsigned char expected[65536], size_t *used) {
    struct result output;
    require(invoke(name, input, path, path_bytes, &output) == 0, "actual borrowed append failed");
    expected_line(expected, used, input->fields[2], output.words, json);
    read_exact(actual_path, expected, *used);
    unlocked(actual_path);
}

static void options_and_bytes(const char *directory) {
    struct inputs input;
    unsigned char expected[65536];
    size_t used = 0;
    const uint64_t tasks[] = {0, 1, UINT64_C(9223372036854775808), UINT64_MAX};
    const char *representations[] = {"null", "\"\"", "\"present\""};
    for (unsigned i = 0; i < 81; ++i) {
        initialize(&input, directory, "options.jsonl", tasks[i % 4]);
        unsigned value = i;
        const char *json[5] = {"\"accepted\"", NULL, NULL, NULL, NULL};
        for (size_t j = 1; j < 5; ++j) {
            unsigned state = value % 3;
            value /= 3;
            json[j] = representations[state];
            if (state == 1) field(&input, j, 1, (i & 1) ? NULL : input.payload + 16, 0);
            if (state == 2) field(&input, j, 1, input.payload + 16, 7);
        }
        char label[64];
        int n = snprintf(label, sizeof(label), "option-%u", i);
        require(n > 0 && (size_t)n < sizeof(label), "option label extent");
        append(label, &input, input.path, strlen((char *)input.path), (char *)input.path,
               json, expected, &used);
    }

    /* Every ASCII control, quote, slash, backslash and Unicode width/surrogate
     * boundary is supplied as actual bytes, including an interior NUL. */
    static const unsigned char value[] =
        "\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0a\x0b\x0c\x0d\x0e\x0f"
        "\x10\x11\x12\x13\x14\x15\x16\x17\x18\x19\x1a\x1b\x1c\x1d\x1e\x1f"
        "\"\\/\x7f\xc2\x80\xdf\xbf\xe0\xa0\x80\xed\x9f\xbf"
        "\xee\x80\x80\xef\xbf\xbf\xf0\x90\x80\x80\xf4\x8f\xbf\xbf";
    static const char encoded[] =
        "\"\\u0000\\u0001\\u0002\\u0003\\u0004\\u0005\\u0006\\u0007\\b\\t\\n\\u000b\\f\\r\\u000e\\u000f"
        "\\u0010\\u0011\\u0012\\u0013\\u0014\\u0015\\u0016\\u0017\\u0018\\u0019\\u001a\\u001b\\u001c\\u001d\\u001e\\u001f"
        "\\\"\\\\/\x7f\xc2\x80\xdf\xbf\xe0\xa0\x80\xed\x9f\xbf"
        "\xee\x80\x80\xef\xbf\xbf\xf0\x90\x80\x80\xf4\x8f\xbf\xbf\"";
    used = 0;
    for (size_t i = 0; i < 5; ++i) {
        initialize(&input, directory, "unicode.jsonl", tasks[i % 4]);
        memcpy(input.payload + 64, value, sizeof(value) - 1);
        field(&input, i, 1, input.payload + 64, sizeof(value) - 1);
        const char *json[5] = {"\"accepted\"", "null", "null", "null", "null"};
        json[i] = encoded;
        char label[64];
        int n = snprintf(label, sizeof(label), "unicode-and-nul-%zu", i);
        require(n > 0 && (size_t)n < sizeof(label), "Unicode label extent");
        append(label, &input, input.path, strlen((char *)input.path), (char *)input.path,
               json, expected, &used);
    }
    initialize(&input, directory, "empty-status.jsonl", UINT64_MAX);
    field(&input, 0, 1, NULL, 0);
    const char *empty[5] = {"\"\"", "null", "null", "null", "null"};
    used = 0;
    append("empty-status-null-pointer", &input, input.path, strlen((char *)input.path),
           (char *)input.path, empty, expected, &used);

    initialize(&input, directory, "raw_\xff.jsonl", 0);
    const char *plain[5] = {"\"accepted\"", "null", "null", "null", "null"};
    used = 0;
    append("raw-unix-path-byte", &input, input.path, strlen((char *)input.path),
           (char *)input.path, plain, expected, &used);
}

static void overlaps(const char *directory) {
    struct inputs input;
    unsigned char expected[65536];
    size_t used = 0;
    initialize(&input, directory, "overlapping-fields.jsonl", UINT64_MAX);
    memcpy(input.payload, "abcdef", 6);
    field(&input, 0, 1, input.payload, 6);
    field(&input, 1, 1, input.payload + 2, 4);
    field(&input, 2, 1, input.payload + 1, 4);
    field(&input, 3, 1, input.payload, 6);
    field(&input, 4, 1, input.payload + 6, 0);
    const char *shared[5] = {"\"abcdef\"", "\"cdef\"", "\"bcde\"", "\"abcdef\"", "\"\""};
    append("same-and-partial-field-spans", &input, input.path, strlen((char *)input.path),
           (char *)input.path, shared, expected, &used);

    initialize(&input, directory, "path-field.jsonl", 1);
    const unsigned char *leaf = (const unsigned char *)strrchr((char *)input.path, '/') + 1;
    field(&input, 0, 1, leaf, strlen((const char *)leaf));
    const char *path_json[5] = {"\"path-field.jsonl\"", "null", "null", "null", "null"};
    used = 0;
    append("path-and-field-span", &input, input.path, strlen((char *)input.path),
           (char *)input.path, path_json, expected, &used);

    initialize(&input, directory, "table-field.jsonl", UINT64_C(0x636261));
    field(&input, 0, 1, (const unsigned char *)&input.fields[2], 3);
    const char *table_json[5] = {"\"abc\"", "null", "null", "null", "null"};
    used = 0;
    append("field-table-and-payload", &input, input.path, strlen((char *)input.path),
           (char *)input.path, table_json, expected, &used);

    initialize(&input, directory, "WJAFB01", 7);
    field(&input, 0, 1, (const unsigned char *)input.fields, 7);
    const char *all_json[5] = {"\"WJAFB01\"", "null", "null", "null", "null"};
    used = 0;
    append("path-table-and-payload", &input, (const unsigned char *)input.fields, 7,
           (char *)input.path, all_json, expected, &used);

    for (unsigned reverse = 0; reverse < 2; ++reverse) {
        struct adjacent {
            uint64_t prefix[2], words[38], suffix[2];
        } adjacent;
        const char *name = reverse ? "result-before-fields.jsonl" : "fields-before-result.jsonl";
        initialize(&input, directory, name, reverse);
        memset(&adjacent, 0xa7, sizeof(adjacent));
        uint64_t *fields = adjacent.words + (reverse ? 20 : 0);
        uint64_t *result = adjacent.words + (reverse ? 0 : 18);
        memcpy(fields, input.fields, sizeof(input.fields));
        unsigned char before[sizeof(input)];
        memcpy(before, &input, sizeof(before));
        uint64_t lower = milliseconds();
        uint64_t status = trnm_worker_journal_append_ack_borrowed_v1(
            input.path, strlen((char *)input.path), fields, 144, (unsigned char *)result);
        uint64_t upper = milliseconds();
        require(status == 0 && !memcmp(before, &input, sizeof(before)) &&
                !memcmp(fields, input.fields, sizeof(input.fields)) &&
                adjacent.prefix[0] == CANARY && adjacent.prefix[1] == CANARY &&
                adjacent.suffix[0] == CANARY && adjacent.suffix[1] == CANARY,
                "adjacent non-overlapping fields/result were refused or changed");
        clock_result(result, lower, upper);
        observation(name, status, result);
        const char *json[5] = {"\"accepted\"", "null", "null", "null", "null"};
        used = 0;
        expected_line(expected, &used, input.fields[2], result, json);
        read_exact((char *)input.path, expected, used);
        unlocked((char *)input.path);
    }
}

static void error_cases(const char *directory) {
    struct inputs input;
    struct result output;
    initialize(&input, directory, "invalid-history.jsonl", 9);
    int fd = open((char *)input.path, O_CREAT | O_EXCL | O_WRONLY | O_CLOEXEC, 0600);
    const unsigned char malformed[] = "{\n";
    require(fd >= 0 && write(fd, malformed, 2) == 2 && close(fd) == 0,
            "create actual malformed borrowed history");
    require(invoke("history-eof-object", &input, input.path, strlen((char *)input.path), &output)
            == ((UINT64_C(9) << 32) | 2), "borrowed malformed history status differs");
    const uint64_t diagnostic[8] = {APPEND_MAGIC, 1, 1, 3, 2, 2, 0, 0};
    require(output.words[1] == 3 && output.words[3] == 0 &&
            !memcmp(output.words + 12, diagnostic, sizeof(diagnostic)),
            "complete borrowed history JSON diagnostic differs");
    read_exact((char *)input.path, malformed, 2);
    unlocked((char *)input.path);

    initialize(&input, directory, "nul-path.jsonl", 0);
    size_t prefix = strlen((char *)input.path);
    memcpy(input.path + prefix + 1, "hidden", 6);
    require(invoke("embedded-nul-path", &input, input.path, prefix + 7, &output)
            == ((UINT64_C(3) << 32) | 6), "embedded path NUL was not the original InvalidInput refusal");
    require(output.words[1] == 3 && output.words[12] == APPEND_MAGIC &&
            access((char *)input.path, F_OK) == -1 && errno == ENOENT,
            "borrowed path NUL created a truncated file");

    static const unsigned char bad[][4] = {
        {0x80, 0, 0, 0}, {0xc0, 0xaf, 0, 0}, {0xc1, 0x80, 0, 0}, {0xc2, 0, 0, 0},
        {0xe0, 0x80, 0x80, 0}, {0xed, 0xa0, 0x80, 0}, {0xed, 0xbf, 0xbf, 0},
        {0xf0, 0x80, 0x80, 0x80}, {0xf4, 0x90, 0x80, 0x80}, {0xf5, 0x80, 0x80, 0x80},
        {0xff, 0, 0, 0}, {0xf0, 0x9f, 0x99, 0}, {0xe2, 'x', 0x80, 0}, {0xf0, 0x9f, 'x', 'x'},
    };
    static const size_t lengths[] = {1, 2, 2, 1, 3, 3, 3, 4, 4, 4, 1, 3, 3, 4};
    for (size_t i = 0; i < sizeof(lengths) / sizeof(lengths[0]); ++i) {
        for (size_t j = 0; j < 5; ++j) {
            initialize(&input, directory, "invalid-utf8.jsonl", UINT64_MAX);
            memcpy(input.payload + 64, bad[i], lengths[i]);
            field(&input, j, 1, input.payload + 64, lengths[i]);
            char label[64];
            int n = snprintf(label, sizeof(label), "invalid-utf8-%zu-field-%zu", i, j);
            require(n > 0 && (size_t)n < sizeof(label), "UTF-8 refusal label extent");
            require(invoke(label, &input, input.path, strlen((char *)input.path), &output)
                    == ((UINT64_C(10) << 32) | 102), "invalid UTF-8 did not reach the actual encoder refusal");
            require(output.words[1] == 2 && output.words[2] == 0 && output.words[3] == 102,
                    "invalid UTF-8 stage differs");
            for (size_t k = 12; k < 20; ++k) require(output.words[k] == 0, "invalid UTF-8 entered append");
            require(access((char *)input.path, F_OK) == -1 && errno == ENOENT,
                    "invalid UTF-8 created a journal");
        }
    }
}

static void refuse(const char *name, struct inputs *input, struct result *output,
                   const unsigned char *path, uint64_t path_bytes,
                   const uint64_t *fields, uint64_t fields_bytes, unsigned char *result) {
    unsigned char before[sizeof(*input)], before_output[sizeof(*output)];
    memcpy(before, input, sizeof(before));
    memcpy(before_output, output, sizeof(before_output));
#ifdef TRNM_BORROWED_CLOCK_FIXTURE
    trnm_clock_fixture_set(2, 0, 0, EIO);
#endif
    uint64_t status = trnm_worker_journal_append_ack_borrowed_v1(path, path_bytes, fields, fields_bytes, result);
    require(status == REFUSAL && !memcmp(before, input, sizeof(before)) &&
            !memcmp(before_output, output, sizeof(before_output)),
            "initial borrowed framing/alias refusal changed an input or output byte");
#ifdef TRNM_BORROWED_CLOCK_FIXTURE
    require(trnm_clock_fixture_calls() == 0, "initial borrowed refusal acquired the clock");
#endif
    printf("{\"kind\":\"refusal\",\"case\":\"%s\",\"status\":%" PRIu64
           ",\"all_input_and_output_bytes_preserved\":true}\n", name, status);
    abi_refusals++;
}

static void refusals(const char *directory) {
    struct inputs input;
    struct result output;
    initialize(&input, directory, "must-not-exist.jsonl", UINT64_MAX);
    memset(&output, 0xa7, sizeof(output));
    const uint64_t length = strlen((char *)input.path);
#define REFUSE(name, path, path_bytes, fields, fields_bytes, result) \
    refuse(name, &input, &output, path, path_bytes, fields, fields_bytes, result)
#define DEFAULT_RESULT ((unsigned char *)output.words)
#define RESET() initialize(&input, directory, "must-not-exist.jsonl", UINT64_MAX)
    REFUSE("null-path", NULL, 1, input.fields, 144, DEFAULT_RESULT);
    REFUSE("null-fields", input.path, length, NULL, 144, DEFAULT_RESULT);
    REFUSE("null-result", input.path, length, input.fields, 144, NULL);
    const uint64_t sizes[] = {0, 143, 145, UINT64_MAX};
    for (size_t i = 0; i < sizeof(sizes) / sizeof(sizes[0]); ++i) {
        char label[64];
        int n = snprintf(label, sizeof(label), "field-frame-size-%zu", i);
        require(n > 0 && (size_t)n < sizeof(label), "frame size label extent");
        REFUSE(label, input.path, length, input.fields, sizes[i], DEFAULT_RESULT);
    }
    REFUSE("field-frame-pointer-wrap", input.path, length,
           (const uint64_t *)(uintptr_t)(UINTPTR_MAX - 71), 144, DEFAULT_RESULT);
    REFUSE("result-pointer-wrap", input.path, length, input.fields, 144,
           (unsigned char *)(uintptr_t)(UINTPTR_MAX - 79));
    REFUSE("path-pointer-wrap", (const unsigned char *)(uintptr_t)(UINTPTR_MAX - 1),
           8, input.fields, 144, DEFAULT_RESULT);
    REFUSE("path-negative-extent", input.path, UINT64_C(1) << 63, input.fields, 144, DEFAULT_RESULT);
    input.fields[0] ^= 1;
    REFUSE("field-frame-magic", input.path, length, input.fields, 144, DEFAULT_RESULT);
    RESET();
    input.fields[1] = 143;
    REFUSE("field-frame-declared-bytes", input.path, length, input.fields, 144, DEFAULT_RESULT);
    RESET();
    field(&input, 0, 0, NULL, 0);
    REFUSE("status-absent", input.path, length, input.fields, 144, DEFAULT_RESULT);
    for (size_t i = 0; i < 5; ++i) {
        for (unsigned variant = 0; variant < 5; ++variant) {
            RESET();
            if (variant == 0) field(&input, i, 2, NULL, 0);
            if (variant == 1) field(&input, i, 1, NULL, 1);
            if (variant == 2) field(&input, i, 1, input.payload, UINT64_C(1) << 63);
            if (variant == 3) field(&input, i, 1,
                (const unsigned char *)(uintptr_t)(UINTPTR_MAX - 1), 8);
            if (variant == 4) field(&input, i, 1, DEFAULT_RESULT, 1);
            char label[64];
            int n = snprintf(label, sizeof(label), "field-%zu-refusal-%u", i, variant);
            require(n > 0 && (size_t)n < sizeof(label), "field refusal label extent");
            REFUSE(label, input.path, length, input.fields, 144, DEFAULT_RESULT);
        }
    }
    for (size_t i = 1; i < 5; ++i) {
        for (unsigned variant = 0; variant < 2; ++variant) {
            RESET();
            field(&input, i, 0, variant ? NULL : input.payload, variant ? 1 : 0);
            char label[64];
            int n = snprintf(label, sizeof(label), "absent-field-%zu-residue-%u", i, variant);
            require(n > 0 && (size_t)n < sizeof(label), "absent field label extent");
            REFUSE(label, input.path, length, input.fields, 144, DEFAULT_RESULT);
        }
    }
    RESET();
    REFUSE("result-overlaps-path", input.path, length, input.fields, 144, input.path);
    const size_t offsets[] = {0, 8, 143};
    for (size_t i = 0; i < sizeof(offsets) / sizeof(offsets[0]); ++i) {
        char label[64];
        int n = snprintf(label, sizeof(label), "result-overlaps-field-frame-%zu", i);
        require(n > 0 && (size_t)n < sizeof(label), "frame overlap label extent");
        REFUSE(label, input.path, length, input.fields, 144, (unsigned char *)input.fields + offsets[i]);
    }
    field(&input, 0, 1, DEFAULT_RESULT + 159, 2);
    REFUSE("field-overlaps-one-result-byte", input.path, length, input.fields, 144, DEFAULT_RESULT);
    RESET();
    REFUSE("path-overlaps-one-result-byte", DEFAULT_RESULT + 159, 2, input.fields, 144, DEFAULT_RESULT);
    require(access((char *)input.path, F_OK) == -1 && errno == ENOENT,
            "initial borrowed refusal created a file");
#undef RESET
#undef DEFAULT_RESULT
#undef REFUSE
}

#ifdef TRNM_BORROWED_CLOCK_FIXTURE
static void clock_allocation_order(const char *directory) {
    struct inputs input;
    struct result output;
    unsigned char before[sizeof(input)];
    initialize(&input, directory, "clock-must-precede-allocation.jsonl", UINT64_MAX);
    memcpy(before, &input, sizeof(before));
    struct rlimit original, restricted, restored;
    require(getrlimit(RLIMIT_AS, &original) == 0, "read own address-space limit");
    restricted = original;
    restricted.rlim_cur = 0;
    for (unsigned succeeds = 0; succeeds < 2; ++succeeds) {
        memset(&output, 0xa7, sizeof(output));
        trnm_clock_fixture_set(succeeds ? 1 : 2, 1700000000, 123456789, EIO);
        require(setrlimit(RLIMIT_AS, &restricted) == 0, "constrain only own consumer address space");
        errno = 0;
        void *probe = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        int probe_errno = errno;
        uint64_t status = trnm_worker_journal_append_ack_borrowed_v1(
            input.path, strlen((char *)input.path), input.fields, 144, (unsigned char *)output.words);
        uint64_t calls = trnm_clock_fixture_calls();
        int restore_ok = setrlimit(RLIMIT_AS, &original);
        int read_ok = getrlimit(RLIMIT_AS, &restored);
        if (probe != MAP_FAILED) require(munmap(probe, 4096) == 0, "release unexpected own probe mapping");
        require(restore_ok == 0 && read_ok == 0 && restored.rlim_cur == original.rlim_cur &&
                restored.rlim_max == original.rlim_max, "restore exact own address-space limit");
        require(probe == MAP_FAILED && probe_errno == ENOMEM,
                "own address-space limit did not produce actual mmap ENOMEM");
        require(!memcmp(before, &input, sizeof(before)) && calls == 1,
                "clock/allocation control changed inputs or clock call count");
        canaries(&output);
        uint64_t expected[20] = {0};
        expected[0] = RESULT_MAGIC;
        expected[1] = succeeds ? 2 : 1;
        expected[4] = CLOCK_MAGIC;
        expected[5] = succeeds ? 3 : 1;
        expected[6] = succeeds ? 0 : ((UINT64_C(6) << 32) | EIO);
        if (succeeds) {
            expected[7] = 1700000000;
            expected[8] = 123456789;
            expected[9] = UINT64_C(1700000000123);
        }
        require(status == (succeeds ? ((UINT64_C(5) << 32) | ENOMEM) : expected[6]) &&
                !memcmp(output.words, expected, sizeof(expected)),
                "actual clock failure did not precede actual allocation failure");
        observation(succeeds ? "successful-clock-then-mmap-enomem" : "failed-clock-before-mmap-enomem",
                    status, output.words);
        printf("{\"kind\":\"resource-control\",\"clock_success\":%s,\"clock_calls\":%" PRIu64
               ",\"probe_mmap_errno\":%d,\"soft_limit_before\":%" PRIu64
               ",\"hard_limit_before\":%" PRIu64 ",\"soft_limit_during\":0,\"limits_restored\":true}\n",
               succeeds ? "true" : "false", calls, probe_errno,
               (uint64_t)original.rlim_cur, (uint64_t)original.rlim_max);
        require(access((char *)input.path, F_OK) == -1 && errno == ENOENT,
                "clock/allocation refusal created a journal");
    }
    puts("{\"kind\":\"summary\",\"status\":\"PASS\",\"qualification_clock_fixture\":true,"
         "\"actual_mmap_enomem_controls\":2,\"clock_failure_precedes_allocation\":true,"
         "\"valid_clock_reaches_allocation_failure\":true,\"all_160_result_bytes_checked\":true,"
         "\"own_address_space_limit_restored\":true,\"no_filesystem_effect\":true}");
}
#endif

int main(int argc, char **argv) {
#ifdef TRNM_BORROWED_CLOCK_FIXTURE
    if (argc == 3 && !strcmp(argv[2], "--clock-allocation")) {
        refusals(argv[1]);
        require(abi_refusals == 53, "borrowed fixture framing refusal roster differs");
        clock_allocation_order(argv[1]);
        return ferror(stdout) ? 73 : 0;
    }
#endif
    require(argc == 2, "borrowed consumer requires one owned directory");
    options_and_bytes(argv[1]);
    overlaps(argv[1]);
    error_cases(argv[1]);
    refusals(argv[1]);
    require(successful_appends == 94 && abi_refusals == 53, "borrowed consumer case roster differs");
    puts("{\"kind\":\"summary\",\"status\":\"PASS\",\"successful_appends\":94,"
         "\"option_combinations\":81,\"unicode_and_nul_placements\":5,\"invalid_utf8_refusals\":70,"
         "\"filesystem_errors\":2,\"borrowed_overlap_cases\":4,\"adjacent_result_cases\":2,"
         "\"abi_refusals\":53,\"complete_file_bytes\":true,\"complete_input_preserved\":true,"
         "\"result_canaries\":true,\"live_lock_released\":true,\"no_runtime_observer\":true}");
    return ferror(stdout) ? 73 : 0;
}
