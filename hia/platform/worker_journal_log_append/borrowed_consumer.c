/* Live borrowed Event/Progress consumer of the real thin static archive.
 * No host DTO construction or native business replacement occurs here. */
#ifndef _GNU_SOURCE
#define _GNU_SOURCE 1
#endif
#include "worker_journal_log_append.h"
#include "../worker_journal_ack_append/worker_journal_ack_append.h"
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

#define FIELDS_MAGIC UINT64_C(0x00313042464c4a57)
#define RESULT_MAGIC UINT64_C(0x00313050414c4a57)
#define APPEND_MAGIC UINT64_C(0x0031305050414a57)
#define CANARY UINT64_C(0xa7a7a7a7a7a7a7a7)
#define REFUSAL ((UINT64_C(4) << 32) | 1)

struct inputs {
    uint64_t prefix[2];
    unsigned char path[4096];
    uint64_t fields[16];
    unsigned char payload[1024];
    uint64_t suffix[2];
};
struct result { uint64_t prefix[2], words[12], suffix[2]; };
static unsigned successful_appends, abi_refusals;

static void require(int ok, const char *message) {
    if (!ok) { fprintf(stderr, "%s\n", message); exit(74); }
}

static void field(struct inputs *input, size_t index, const unsigned char *bytes, uint64_t length) {
    require(index < 4, "borrowed Log field index");
    input->fields[8 + index * 2] = (uint64_t)(uintptr_t)bytes;
    input->fields[9 + index * 2] = length;
}

static void initialize(struct inputs *input, const char *directory, const char *name, unsigned kind) {
    memset(input, 0xa7, sizeof(*input));
    int n = snprintf((char *)input->path, sizeof(input->path), "%s/%s", directory, name);
    require(n > 0 && (size_t)n < sizeof(input->path), "owned borrowed Log path extent");
    memset(input->fields, 0, sizeof(input->fields));
    input->fields[0] = FIELDS_MAGIC; input->fields[1] = sizeof(input->fields);
    input->fields[2] = kind; input->fields[3] = input->fields[4] = input->fields[5] = UINT64_MAX;
    if (kind == 1) { input->fields[6] = UINT64_C(2147483648); input->fields[7] = UINT64_C(2147483647); }
    memcpy(input->payload, "present", 7);
    for (size_t i = 0; i < (kind == 1 ? 4U : 3U); ++i) field(input, i, input->payload, 7);
}

static void canaries(const struct result *output) {
    require(output->prefix[0] == CANARY && output->prefix[1] == CANARY &&
            output->suffix[0] == CANARY && output->suffix[1] == CANARY,
            "borrowed Log changed result canaries");
}

static void observation(const char *name, uint64_t status, const uint64_t *words, size_t count) {
    printf("{\"kind\":\"operation\",\"case\":\"%s\",\"status\":%" PRIu64 ",\"result\":[", name, status);
    for (size_t i = 0; i < count; ++i) printf("%s%" PRIu64, i ? "," : "", words[i]);
    puts("],\"input_preserved\":true,\"result_canaries\":true}");
}

static uint64_t invoke(const char *name, struct inputs *input, const unsigned char *path,
                       uint64_t path_bytes, struct result *output) {
    unsigned char before[sizeof(*input)];
    memcpy(before, input, sizeof(before)); memset(output, 0xa7, sizeof(*output));
    uint64_t status = trnm_worker_journal_append_log_borrowed_v1(
        path, path_bytes, input->fields, sizeof(input->fields),
        (trnm_worker_journal_log_append_result *)(void *)output->words);
    require(!memcmp(before, input, sizeof(before)), "borrowed Log changed any live input or canary");
    canaries(output); require(output->words[0] == RESULT_MAGIC, "borrowed Log result magic differs");
    observation(name, status, output->words, 12);
    return status;
}

static void read_exact(const char *path, const unsigned char *expected, size_t count) {
    unsigned char actual[65536];
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    require(fd >= 0 && count < sizeof(actual), "open complete borrowed Log result");
    size_t used = 0;
    for (;;) {
        ssize_t n = read(fd, actual + used, sizeof(actual) - used);
        if (n < 0 && errno == EINTR) continue;
        require(n >= 0, "read complete borrowed Log result");
        if (!n) break;
        used += (size_t)n; require(used < sizeof(actual), "bounded complete Log observation overflow");
    }
    require(close(fd) == 0 && used == count && !memcmp(actual, expected, count),
            "complete borrowed Log file bytes differ");
}

static void unlocked(const char *path) {
    struct stat metadata;
    require(stat(path, &metadata) == 0 && S_ISREG(metadata.st_mode) &&
            (metadata.st_mode & 0777) == 0600 && metadata.st_uid == getuid() && metadata.st_nlink == 1,
            "borrowed Log file metadata differs");
    int fd = open(path, O_RDWR | O_CLOEXEC);
    require(fd >= 0 && flock(fd, LOCK_EX | LOCK_NB) == 0, "shared Log owner retained its lock");
    require(flock(fd, LOCK_UN) == 0 && close(fd) == 0, "release observed shared Log lock");
}

static const char *timestamp(const struct inputs *input) {
    uint64_t low = input->fields[3], high = input->fields[4];
    if (low == 0 && high == 0) return "0";
    if (low == UINT64_MAX && high == 0) return "18446744073709551615";
    if (low == 0 && high == 1) return "18446744073709551616";
    require(low == UINT64_MAX && high == UINT64_MAX, "unexpected observed scalar fixture");
    return "340282366920938463463374607431768211455";
}

static int64_t signed_rc(uint64_t value) {
    require(value <= UINT32_MAX, "independent signed return-code fixture extent");
    return value <= INT32_MAX ? (int64_t)value : (int64_t)value - INT64_C(4294967296);
}

static void expected_line(unsigned char expected[65536], size_t *used, const struct inputs *input,
                          const uint64_t result[12], const char *json[4]) {
    require(result[1] == 2 && result[3] == 0 && result[4] == APPEND_MAGIC,
            "successful borrowed Log phase differs");
    for (size_t i = 5; i < 12; ++i) require(result[i] == 0, "successful Log diagnostic is not zero");
    int n;
    if (input->fields[2] == 1) {
        n = snprintf((char *)expected + *used, 65536 - *used,
            "{\"ts_unix_ms\":%s,\"run_id\":%s,\"event_type\":%s,\"task_id\":%" PRIu64
            ",\"status\":%s,\"reason_code\":%s,\"commit_rc\":%" PRId64 ",\"reveal_rc\":%" PRId64 "}\n",
            timestamp(input), json[0], json[1], input->fields[5], json[2], json[3],
            signed_rc(input->fields[6]), signed_rc(input->fields[7]));
    } else {
        n = snprintf((char *)expected + *used, 65536 - *used,
            "{\"ts_unix_ms\":%s,\"run_id\":%s,\"task_id\":%" PRIu64 ",\"state\":%s,\"note\":%s}\n",
            timestamp(input), json[0], input->fields[5], json[1], json[2]);
    }
    require(n > 0 && (size_t)n < 65536 - *used && result[2] == (uint64_t)n - 1,
            "complete borrowed Log serialized extent differs");
    *used += (size_t)n; successful_appends++;
}

static void append(const char *name, struct inputs *input, const unsigned char *path, uint64_t path_bytes,
                   const char *actual_path, const char *json[4], unsigned char expected[65536], size_t *used) {
    struct result output;
    require(invoke(name, input, path, path_bytes, &output) == 0, "actual borrowed Log append failed");
    expected_line(expected, used, input, output.words, json);
    read_exact(actual_path, expected, *used); unlocked(actual_path);
}

static void fields_and_bytes(const char *directory) {
    struct inputs input;
    unsigned char expected[65536];
    const uint64_t tasks[] = {0, 1, UINT64_C(9223372036854775808), UINT64_MAX};
    const uint64_t lows[] = {0, UINT64_MAX, 0, UINT64_MAX}, highs[] = {0, 0, 1, UINT64_MAX};
    const uint64_t returns[] = {0, INT32_MAX, UINT64_C(2147483648), UINT32_MAX};
    for (unsigned kind = 1; kind <= 2; ++kind) {
        size_t used = 0;
        unsigned count = kind == 1 ? 4 : 3;
        for (unsigned mask = 0; mask < (1U << count); ++mask) {
            initialize(&input, directory, kind == 1 ? "event-fields.jsonl" : "progress-fields.jsonl", kind);
            unsigned scalar = mask % 4;
            input.fields[3] = lows[scalar]; input.fields[4] = highs[scalar]; input.fields[5] = tasks[scalar];
            if (kind == 1) { input.fields[6] = returns[scalar]; input.fields[7] = returns[3 - scalar]; }
            const char *json[4] = {NULL, NULL, NULL, NULL};
            for (unsigned i = 0; i < count; ++i) {
                int present = (mask & (1U << i)) != 0;
                field(&input, i, present ? input.payload : (((mask + i) & 1) ? input.payload : NULL), present ? 7 : 0);
                json[i] = present ? "\"present\"" : "\"\"";
            }
            char label[64];
            require(snprintf(label, sizeof(label), "kind-%u-field-mask-%u", kind, mask) > 0, "field-mask label");
            append(label, &input, input.path, strlen((char *)input.path), (char *)input.path, json, expected, &used);
        }
    }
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
    size_t used = 0;
    for (unsigned kind = 1; kind <= 2; ++kind) {
        for (unsigned i = 0; i < (kind == 1 ? 4U : 3U); ++i) {
            initialize(&input, directory, "unicode-and-nul.jsonl", kind);
            memcpy(input.payload + 64, value, sizeof(value) - 1);
            field(&input, i, input.payload + 64, sizeof(value) - 1);
            const char *json[4] = {"\"present\"", "\"present\"", "\"present\"", "\"present\""};
            json[i] = encoded;
            char label[64];
            require(snprintf(label, sizeof(label), "kind-%u-unicode-field-%u", kind, i) > 0, "Unicode label");
            append(label, &input, input.path, strlen((char *)input.path), (char *)input.path, json, expected, &used);
        }
        initialize(&input, directory, kind == 1 ? "event_\xff.jsonl" : "progress_\xff.jsonl", kind);
        const char *json[4] = {"\"present\"", "\"present\"", "\"present\"", "\"present\""};
        unsigned char raw_expected[65536]; size_t raw_used = 0;
        append(kind == 1 ? "event-raw-unix-path" : "progress-raw-unix-path", &input,
               input.path, strlen((char *)input.path), (char *)input.path, json, raw_expected, &raw_used);
    }
}

static void overlaps(const char *directory) {
    struct inputs input;
    unsigned char expected[65536], shared_expected[65536];
    size_t shared_used = 0;
    for (unsigned kind = 1; kind <= 2; ++kind) {
        for (unsigned mode = 0; mode < 4; ++mode) {
            char name[64], label[80];
            require(snprintf(name, sizeof(name), "overlap-%u-%u.jsonl", kind, mode) > 0, "overlap file name");
            initialize(&input, directory, name, kind);
            const char *json[4] = {"\"present\"", "\"present\"", "\"present\"", "\"present\""};
            const unsigned char *path = input.path;
            size_t path_bytes = strlen((char *)input.path);
            char path_json[80];
            if (mode == 0) {
                memcpy(input.payload, "abcdef", 6);
                field(&input, 0, input.payload, 6); field(&input, 1, input.payload + 2, 4);
                field(&input, 2, input.payload + 1, 4);
                if (kind == 1) field(&input, 3, input.payload, 6);
                json[0] = "\"abcdef\""; json[1] = "\"cdef\""; json[2] = "\"bcde\""; json[3] = "\"abcdef\"";
            } else if (mode == 1) {
                const unsigned char *leaf = (const unsigned char *)strrchr((char *)input.path, '/') + 1;
                field(&input, 0, leaf, strlen((const char *)leaf));
                require(snprintf(path_json, sizeof(path_json), "\"%s\"", name) > 0, "path expected string");
                json[0] = path_json;
            } else if (mode == 2) {
                input.fields[5] = UINT64_C(0x636261);
                field(&input, 0, (const unsigned char *)&input.fields[5], 3); json[0] = "\"abc\"";
            } else {
                initialize(&input, directory, "WJLFB01", kind);
                field(&input, 0, (const unsigned char *)input.fields, 7); json[0] = "\"WJLFB01\"";
                path = (const unsigned char *)input.fields; path_bytes = 7;
            }
            require(snprintf(label, sizeof(label), "kind-%u-overlap-%u", kind, mode) > 0, "overlap label");
            size_t used = 0;
            /* The one shared relative path is intentionally resumed by kind2. */
            append(label, &input, path, path_bytes, (char *)input.path, json,
                   mode == 3 ? shared_expected : expected, mode == 3 ? &shared_used : &used);
        }
        for (unsigned reverse = 0; reverse < 2; ++reverse) {
            struct { uint64_t prefix[2], words[28], suffix[2]; } adjacent;
            char name[64];
            require(snprintf(name, sizeof(name), "adjacent-%u-%u.jsonl", kind, reverse) > 0, "adjacent label");
            initialize(&input, directory, name, kind); memset(&adjacent, 0xa7, sizeof(adjacent));
            uint64_t *fields = adjacent.words + (reverse ? 12 : 0);
            uint64_t *result = adjacent.words + (reverse ? 0 : 16);
            memcpy(fields, input.fields, sizeof(input.fields));
            unsigned char before[sizeof(input)]; memcpy(before, &input, sizeof(before));
            uint64_t status = trnm_worker_journal_append_log_borrowed_v1(
                input.path, strlen((char *)input.path), fields, 128,
                (trnm_worker_journal_log_append_result *)(void *)result);
            require(status == 0 && !memcmp(before, &input, sizeof(before)) &&
                    !memcmp(fields, input.fields, sizeof(input.fields)) && adjacent.prefix[0] == CANARY &&
                    adjacent.prefix[1] == CANARY && adjacent.suffix[0] == CANARY && adjacent.suffix[1] == CANARY,
                    "adjacent disjoint fields/result rejected or changed");
            observation(name, status, result, 12);
            const char *json[4] = {"\"present\"", "\"present\"", "\"present\"", "\"present\""};
            size_t used = 0; expected_line(expected, &used, &input, result, json);
            read_exact((char *)input.path, expected, used); unlocked((char *)input.path);
        }
    }
}

static void error_cases(const char *directory) {
    struct inputs input;
    struct result output;
    for (unsigned kind = 1; kind <= 2; ++kind) {
        initialize(&input, directory, kind == 1 ? "event-history.jsonl" : "progress-history.jsonl", kind);
        int fd = open((char *)input.path, O_CREAT | O_EXCL | O_WRONLY | O_CLOEXEC, 0600);
        require(fd >= 0 && write(fd, "{\n", 2) == 2 && close(fd) == 0, "create malformed borrowed history");
        require(invoke(kind == 1 ? "event-history-eof" : "progress-history-eof", &input,
                       input.path, strlen((char *)input.path), &output) == ((UINT64_C(9) << 32) | 2),
                "borrowed Log history error differs");
        const uint64_t diagnostic[8] = {APPEND_MAGIC, 1, 1, 3, 2, 2, 0, 0};
        require(output.words[1] == 2 && output.words[3] == 0 &&
                !memcmp(output.words + 4, diagnostic, sizeof(diagnostic)), "full Log history diagnostic differs");
        read_exact((char *)input.path, (const unsigned char *)"{\n", 2); unlocked((char *)input.path);
        initialize(&input, directory, kind == 1 ? "event-nul.jsonl" : "progress-nul.jsonl", kind);
        size_t length = strlen((char *)input.path); memcpy(input.path + length + 1, "hidden", 6);
        require(invoke(kind == 1 ? "event-nul-path" : "progress-nul-path", &input,
                       input.path, length + 7, &output) == ((UINT64_C(3) << 32) | 6)
                && output.words[1] == 2 && output.words[4] == APPEND_MAGIC &&
                access((char *)input.path, F_OK) == -1 && errno == ENOENT, "NUL path created a truncated file");
    }
    static const unsigned char bad[][4] = {
        {0x80,0,0,0}, {0xc0,0xaf,0,0}, {0xc1,0x80,0,0}, {0xc2,0,0,0},
        {0xe0,0x80,0x80,0}, {0xed,0xa0,0x80,0}, {0xed,0xbf,0xbf,0},
        {0xf0,0x80,0x80,0x80}, {0xf4,0x90,0x80,0x80}, {0xf5,0x80,0x80,0x80},
        {0xff,0,0,0}, {0xf0,0x9f,0x99,0}, {0xe2,'x',0x80,0}, {0xf0,0x9f,'x','x'},
    };
    static const size_t lengths[] = {1,2,2,1,3,3,3,4,4,4,1,3,3,4};
    for (unsigned kind = 1; kind <= 2; ++kind) {
        for (size_t i = 0; i < sizeof(lengths) / sizeof(lengths[0]); ++i) {
            for (unsigned j = 0; j < (kind == 1 ? 4U : 3U); ++j) {
                initialize(&input, directory, "invalid-utf8.jsonl", kind);
                memcpy(input.payload + 64, bad[i], lengths[i]); field(&input, j, input.payload + 64, lengths[i]);
                char label[80];
                require(snprintf(label, sizeof(label), "kind-%u-invalid-utf8-%zu-field-%u", kind, i, j) > 0,
                        "UTF-8 label");
                require(invoke(label, &input, input.path, strlen((char *)input.path), &output)
                        == ((UINT64_C(10) << 32) | 102) && output.words[1] == 1 &&
                        output.words[2] == 0 && output.words[3] == 102, "actual encoder refusal differs");
                for (unsigned k = 4; k < 12; ++k) require(output.words[k] == 0, "UTF-8 refusal entered append");
                require(access((char *)input.path, F_OK) == -1 && errno == ENOENT, "bad UTF-8 created a file");
            }
        }
    }
}

static void refuse(const char *name, struct inputs *input, struct result *output,
                   const unsigned char *path, uint64_t path_bytes, const uint64_t *fields,
                   uint64_t fields_bytes, trnm_worker_journal_log_append_result *result) {
    unsigned char before[sizeof(*input)], old_result[sizeof(*output)];
    memcpy(before, input, sizeof(before)); memcpy(old_result, output, sizeof(old_result));
    uint64_t status = trnm_worker_journal_append_log_borrowed_v1(path, path_bytes, fields, fields_bytes, result);
    require(status == REFUSAL && !memcmp(before, input, sizeof(before)) &&
            !memcmp(old_result, output, sizeof(old_result)), "framing/alias refusal changed live input or output");
    printf("{\"kind\":\"refusal\",\"case\":\"%s\",\"status\":%" PRIu64
           ",\"all_input_and_output_bytes_preserved\":true}\n", name, status);
    abi_refusals++;
}

static void refusals(const char *directory) {
    struct inputs input;
    struct result output;
    initialize(&input, directory, "must-not-exist.jsonl", 1); memset(&output, 0xa7, sizeof(output));
    const uint64_t length = strlen((char *)input.path);
#define RESULT ((trnm_worker_journal_log_append_result *)(void *)output.words)
#define RESET(kind) initialize(&input, directory, "must-not-exist.jsonl", kind)
#define REFUSE(name, path, bytes, fields, size, out) refuse(name, &input, &output, path, bytes, fields, size, out)
    REFUSE("null-path", NULL, 1, input.fields, 128, RESULT);
    REFUSE("null-fields", input.path, length, NULL, 128, RESULT);
    REFUSE("null-result", input.path, length, input.fields, 128, NULL);
    const uint64_t sizes[] = {0,127,129,UINT64_MAX};
    for (unsigned i = 0; i < 4; ++i) {
        char label[64]; require(snprintf(label, sizeof(label), "frame-size-%u", i) > 0, "size label");
        REFUSE(label, input.path, length, input.fields, sizes[i], RESULT);
    }
    REFUSE("frame-pointer-wrap", input.path, length, (const uint64_t *)(uintptr_t)(UINTPTR_MAX - 63), 128, RESULT);
    REFUSE("result-pointer-wrap", input.path, length, input.fields, 128,
           (trnm_worker_journal_log_append_result *)(uintptr_t)(UINTPTR_MAX - 47));
    REFUSE("path-pointer-wrap", (const unsigned char *)(uintptr_t)(UINTPTR_MAX - 1), 8, input.fields, 128, RESULT);
    REFUSE("path-negative-length", input.path, UINT64_C(1) << 63, input.fields, 128, RESULT);
    input.fields[0] ^= 1; REFUSE("frame-magic", input.path, length, input.fields, 128, RESULT);
    RESET(1); input.fields[1] = 127; REFUSE("frame-declared-size", input.path, length, input.fields, 128, RESULT);
    const uint64_t kinds[] = {0,3,UINT64_MAX};
    for (unsigned i = 0; i < 3; ++i) {
        RESET(1); input.fields[2] = kinds[i];
        char label[64]; require(snprintf(label, sizeof(label), "invalid-kind-%u", i) > 0, "kind label");
        REFUSE(label, input.path, length, input.fields, 128, RESULT);
    }
    for (unsigned i = 0; i < 2; ++i) {
        RESET(1); input.fields[6 + i] = UINT64_C(1) << 32;
        char label[64]; require(snprintf(label, sizeof(label), "event-rc-high-bits-%u", i) > 0, "RC label");
        REFUSE(label, input.path, length, input.fields, 128, RESULT);
        RESET(2); input.fields[6 + i] = 1;
        require(snprintf(label, sizeof(label), "progress-unused-rc-%u", i) > 0, "unused RC label");
        REFUSE(label, input.path, length, input.fields, 128, RESULT);
        RESET(2); input.fields[14 + i] = i ? 1 : (uint64_t)(uintptr_t)input.payload;
        require(snprintf(label, sizeof(label), "progress-unused-field-%u", i) > 0, "unused field label");
        REFUSE(label, input.path, length, input.fields, 128, RESULT);
    }
    for (unsigned kind = 1; kind <= 2; ++kind) {
        for (unsigned i = 0; i < (kind == 1 ? 4U : 3U); ++i) {
            for (unsigned mode = 0; mode < 4; ++mode) {
                RESET(kind);
                if (mode == 0) field(&input, i, NULL, 1);
                if (mode == 1) field(&input, i, input.payload, UINT64_C(1) << 63);
                if (mode == 2) field(&input, i, (const unsigned char *)(uintptr_t)(UINTPTR_MAX - 1), 8);
                if (mode == 3) field(&input, i, (const unsigned char *)output.words, 1);
                char label[80];
                require(snprintf(label, sizeof(label), "kind-%u-field-%u-framing-%u", kind, i, mode) > 0,
                        "field framing label");
                REFUSE(label, input.path, length, input.fields, 128, RESULT);
            }
        }
    }
    RESET(1);
    REFUSE("result-overlaps-path", input.path, length, input.fields, 128,
           (trnm_worker_journal_log_append_result *)(void *)input.path);
    const size_t offsets[] = {0,8,127};
    for (unsigned i = 0; i < 3; ++i) {
        char label[64]; require(snprintf(label, sizeof(label), "result-frame-alias-%u", i) > 0, "alias label");
        REFUSE(label, input.path, length, input.fields, 128,
               (trnm_worker_journal_log_append_result *)(void *)((unsigned char *)input.fields + offsets[i]));
    }
    field(&input, 0, (const unsigned char *)output.words + 95, 2);
    REFUSE("field-overlaps-one-result-byte", input.path, length, input.fields, 128, RESULT);
    RESET(1);
    REFUSE("path-overlaps-one-result-byte", (const unsigned char *)output.words + 95, 2, input.fields, 128, RESULT);
    require(access((char *)input.path, F_OK) == -1 && errno == ENOENT, "framing refusal created a file");
#undef REFUSE
#undef RESET
#undef RESULT
}

static uint64_t milliseconds(void) {
    struct timespec value;
    require(clock_gettime(CLOCK_REALTIME, &value) == 0 && value.tv_sec >= 0 &&
            (uint64_t)value.tv_sec <= UINT64_MAX / 1000, "real mixed Ack clock");
    return (uint64_t)value.tv_sec * 1000 + (uint64_t)value.tv_nsec / 1000000;
}

static void mixed_recovery(const char *directory) {
    struct inputs input;
    unsigned char expected[65536]; size_t used = 0;
    const char *json[4] = {"\"present\"", "\"present\"", "\"present\"", "\"present\""};
    for (unsigned round = 0; round < 2; ++round) {
        for (unsigned kind = 1; kind <= 2; ++kind) {
            initialize(&input, directory, "borrowed-mixed.jsonl", kind);
            char label[64]; require(snprintf(label, sizeof(label), "mixed-%u-kind-%u", round, kind) > 0, "mixed label");
            append(label, &input, input.path, strlen((char *)input.path), (char *)input.path, json, expected, &used);
        }
        uint64_t fields[18] = {0};
        fields[0] = UINT64_C(0x0031304246414a57); fields[1] = sizeof(fields); fields[2] = round ? UINT64_MAX : 0;
        fields[3] = 1; fields[4] = (uint64_t)(uintptr_t)input.payload; fields[5] = 7;
        struct { uint64_t prefix[2], words[20], suffix[2]; } out;
        unsigned char before[sizeof(input)]; uint64_t old_fields[18];
        memcpy(before, &input, sizeof(before)); memcpy(old_fields, fields, sizeof(fields)); memset(&out, 0xa7, sizeof(out));
        uint64_t lower = milliseconds();
        uint64_t status = trnm_worker_journal_append_ack_borrowed_v1(input.path, strlen((char *)input.path),
                          fields, sizeof(fields), (unsigned char *)out.words);
        uint64_t upper = milliseconds();
        require(status == 0 && !memcmp(before, &input, sizeof(before)) && !memcmp(old_fields, fields, sizeof(fields)) &&
                out.prefix[0] == CANARY && out.prefix[1] == CANARY && out.suffix[0] == CANARY && out.suffix[1] == CANARY,
                "borrowed shared Ack failed or changed caller storage");
        require(out.words[0] == UINT64_C(0x0031304f41414a57) && out.words[1] == 3 && out.words[3] == 0 &&
                out.words[4] == UINT64_C(0x3130524b4c435757) && out.words[5] == 3 && out.words[6] == 0 &&
                out.words[9] >= lower && out.words[9] <= upper && out.words[10] == 0 && out.words[11] == 0 &&
                out.words[12] == APPEND_MAGIC, "borrowed shared Ack diagnostic differs");
        for (unsigned i = 13; i < 20; ++i) require(out.words[i] == 0, "successful mixed Ack diagnostic residue");
        observation(round ? "mixed-borrowed-ack-1" : "mixed-borrowed-ack-0", status, out.words, 20);
        int n = snprintf((char *)expected + used, sizeof(expected) - used,
            "{\"ts_unix_ms\":%" PRIu64 ",\"task_id\":%" PRIu64
            ",\"status\":\"present\",\"commit_tx_hash\":null,\"reveal_tx_hash\":null,\"reason_code\":null,\"run_id\":null}\n",
            out.words[9], fields[2]);
        require(n > 0 && (size_t)n < sizeof(expected) - used && out.words[2] + 1 == (uint64_t)n, "mixed Ack extent");
        used += (size_t)n; read_exact((char *)input.path, expected, used); unlocked((char *)input.path);
    }
}

static void allocation_errors(const char *directory) {
    for (unsigned kind = 1; kind <= 2; ++kind) {
        struct inputs input; struct result output;
        initialize(&input, directory, "allocation-must-not-create.jsonl", kind);
        unsigned char before[sizeof(input)]; memcpy(before, &input, sizeof(before)); memset(&output, 0xa7, sizeof(output));
        struct rlimit original, restricted, restored;
        require(getrlimit(RLIMIT_AS, &original) == 0, "read own address-space limit");
        restricted = original; restricted.rlim_cur = 0;
        require(setrlimit(RLIMIT_AS, &restricted) == 0, "constrain only own process address space");
        errno = 0;
        void *probe = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        int probe_errno = errno;
        uint64_t status = trnm_worker_journal_append_log_borrowed_v1(
            input.path, strlen((char *)input.path), input.fields, sizeof(input.fields),
            (trnm_worker_journal_log_append_result *)(void *)output.words);
        int restore_ok = setrlimit(RLIMIT_AS, &original), read_ok = getrlimit(RLIMIT_AS, &restored);
        if (probe != MAP_FAILED) require(munmap(probe, 4096) == 0, "release unexpected probe mapping");
        require(restore_ok == 0 && read_ok == 0 && restored.rlim_cur == original.rlim_cur &&
                restored.rlim_max == original.rlim_max, "restore exact own address-space limit");
        require(probe == MAP_FAILED && probe_errno == ENOMEM, "owned mmap probe did not fail with ENOMEM");
        require(!memcmp(before, &input, sizeof(before)), "allocation failure changed input"); canaries(&output);
        uint64_t expected[12] = {0}; expected[0] = RESULT_MAGIC; expected[1] = 1;
        require(status == ((UINT64_C(5) << 32) | ENOMEM) && !memcmp(output.words, expected, sizeof(expected)),
                "actual Log allocation failure result differs");
        observation(kind == 1 ? "event-mmap-enomem" : "progress-mmap-enomem", status, output.words, 12);
        printf("{\"kind\":\"resource-control\",\"record_kind\":%u,\"probe_mmap_errno\":%d,"
               "\"soft_limit_before\":%" PRIu64 ",\"hard_limit_before\":%" PRIu64
               ",\"soft_limit_during\":0,\"limits_restored\":true}\n",
               kind, probe_errno, (uint64_t)original.rlim_cur, (uint64_t)original.rlim_max);
        require(access((char *)input.path, F_OK) == -1 && errno == ENOENT, "allocation failure made a file");
    }
    puts("{\"kind\":\"summary\",\"status\":\"PASS\",\"actual_mmap_enomem_controls\":2,"
         "\"all_96_result_bytes_checked\":true,\"own_address_space_limit_restored\":true,\"no_filesystem_effect\":true}");
}

int main(int argc, char **argv) {
    require(argc == 2 || (argc == 3 && !strcmp(argv[2], "--allocation-errors")), "owned borrowed Log directory required");
    if (argc == 3) {
        refusals(argv[1]); require(abi_refusals == 56, "allocation run framing roster differs");
        allocation_errors(argv[1]); return ferror(stdout) ? 73 : 0;
    }
    fields_and_bytes(argv[1]); overlaps(argv[1]); error_cases(argv[1]); refusals(argv[1]); mixed_recovery(argv[1]);
    require(successful_appends == 49 && abi_refusals == 56, "borrowed Log complete case roster differs");
    puts("{\"kind\":\"summary\",\"status\":\"PASS\",\"successful_log_appends\":49,"
         "\"mixed_ack_appends\":2,\"field_empty_combinations\":24,\"unicode_and_nul_placements\":7,"
         "\"invalid_utf8_refusals\":98,\"filesystem_errors\":4,\"borrowed_overlap_cases\":8,"
         "\"adjacent_result_cases\":4,\"abi_refusals\":56,\"complete_file_bytes\":true,"
         "\"complete_input_preserved\":true,\"result_canaries\":true,\"live_lock_released\":true,"
         "\"no_runtime_observer\":true}");
    return ferror(stdout) ? 73 : 0;
}
