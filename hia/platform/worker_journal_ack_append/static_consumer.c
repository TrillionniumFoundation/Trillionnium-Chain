/* Ordinary live-file consumer of the source-bound static Ack owner.
 * This executable supplies owned records and observes the actual result/files.
 * It provides no clock override, business callback or dynamic native loader.
 */
#define _POSIX_C_SOURCE 200809L
#include "worker_journal_ack_append.h"
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#define ACK_MAGIC UINT64_C(0x3130524b43414a57)
#define RESULT_MAGIC UINT64_C(0x0031304f41414a57)
#define CLOCK_MAGIC UINT64_C(0x3130524b4c435757)
#define APPEND_MAGIC UINT64_C(0x0031305050414a57)
#define CANARY UINT64_C(0xa7a7a7a7a7a7a7a7)

static void require(int ok, const char *message) {
    if (!ok) { fprintf(stderr, "%s\n", message); exit(74); }
}

static size_t record(unsigned char *out, size_t capacity, uint64_t task,
                     const char *const strings[5]) {
    uint64_t words[32] = {0};
    size_t length = 256;
    require(capacity >= length, "caller record capacity");
    words[0] = ACK_MAGIC;
    words[10] = UINT64_MAX;
    words[12] = words[13] = UINT64_MAX; /* Must be replaced privately by real time. */
    words[14] = task;
    for (size_t i = 0; i < 5; ++i) {
        if (strings[i]) {
            size_t n = strlen(strings[i]);
            require(n <= capacity - length, "caller owned string extent");
            words[15] |= UINT64_C(1) << i;
            words[16 + i * 2] = length - 256;
            words[17 + i * 2] = n;
            memcpy(out + length, strings[i], n);
            length += n;
        }
    }
    words[1] = length;
    words[26] = length - 256;
    memcpy(out, words, sizeof(words));
    return length;
}

static uint64_t milliseconds(void) {
    struct timespec value;
    require(clock_gettime(CLOCK_REALTIME, &value) == 0 && value.tv_sec >= 0,
            "ordinary caller real clock");
    require((uint64_t)value.tv_sec <= UINT64_MAX / 1000, "caller clock observation extent");
    return (uint64_t)value.tv_sec * 1000 + (uint64_t)value.tv_nsec / 1000000;
}

static void read_exact_file(const char *path, const unsigned char *expected, size_t count) {
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    unsigned char bytes[8192];
    require(fd >= 0 && count < sizeof(bytes), "open complete consumer result");
    size_t used = 0;
    for (;;) {
        ssize_t n = read(fd, bytes + used, sizeof(bytes) - used);
        if (n < 0 && errno == EINTR) continue;
        require(n >= 0, "read complete consumer result");
        if (!n) break;
        used += (size_t)n;
        require(used < sizeof(bytes), "consumer result exceeded exact observation extent");
    }
    require(close(fd) == 0 && used == count && !memcmp(bytes, expected, count),
            "complete appended bytes differ");
}

static void check_unlocked(const char *path) {
    int fd = open(path, O_RDWR | O_CLOEXEC);
    require(fd >= 0 && flock(fd, LOCK_EX | LOCK_NB) == 0, "Ack owner retained its advisory lock");
    require(flock(fd, LOCK_UN) == 0 && close(fd) == 0, "release ordinary observation lock");
}

static uint64_t invoke(const char *path, const unsigned char *input, size_t length,
                       uint64_t output[20]) {
    unsigned char before[2048];
    struct guarded_result {
        uint64_t prefix[2], words[20], suffix[2];
    } guarded;
    require(length <= sizeof(before), "consumer input extent");
    memcpy(before, input, length);
    memset(&guarded, 0xa7, sizeof(guarded));
    uint64_t lower = milliseconds();
    uint64_t status = trnm_worker_journal_append_ack_v1(
        (const unsigned char *)path, strlen(path), input, length, (unsigned char *)guarded.words);
    uint64_t upper = milliseconds();
    require(!memcmp(input, before, length), "native Ack changed caller record");
    require(guarded.prefix[0] == CANARY && guarded.prefix[1] == CANARY &&
            guarded.suffix[0] == CANARY && guarded.suffix[1] == CANARY,
            "native Ack changed result canaries");
    require(guarded.words[0] == RESULT_MAGIC && guarded.words[1] == 3 &&
            guarded.words[3] == 0 && guarded.words[4] == CLOCK_MAGIC &&
            guarded.words[5] == 3 && guarded.words[6] == 0 &&
            guarded.words[10] == 0 && guarded.words[11] == 0 &&
            guarded.words[12] == APPEND_MAGIC,
            "native Ack result phase/clock/append contract differs");
    require(guarded.words[9] >= lower && guarded.words[9] <= upper,
            "native Ack timestamp is outside the actual call interval");
    memcpy(output, guarded.words, sizeof(guarded.words));
    return status;
}

int main(int argc, char **argv) {
    require(argc == 2, "ordinary consumer requires one owned directory");
    char path[4096], broken[4096];
    int n = snprintf(path, sizeof(path), "%s/acks.jsonl", argv[1]);
    require(n > 0 && (size_t)n < sizeof(path), "owned Ack path extent");
    n = snprintf(broken, sizeof(broken), "%s/broken.jsonl", argv[1]);
    require(n > 0 && (size_t)n < sizeof(broken), "owned error path extent");

    unsigned char input[2048], expected[8192];
    uint64_t result[20];
    size_t expected_bytes = 0;
    const char *const variants[3][5] = {
        {"accepted", NULL, NULL, NULL, NULL},
        {"rejected", "", "", "", ""},
        {"acc\"epted", "commit\\value", "reveal\nvalue", "reason\tvalue", "\xe6\xb1\x89\xf0\x9f\x99\x82"},
    };
    const char *tails[3] = {
        "\"status\":\"accepted\",\"commit_tx_hash\":null,\"reveal_tx_hash\":null,\"reason_code\":null,\"run_id\":null}\n",
        "\"status\":\"rejected\",\"commit_tx_hash\":\"\",\"reveal_tx_hash\":\"\",\"reason_code\":\"\",\"run_id\":\"\"}\n",
        "\"status\":\"acc\\\"epted\",\"commit_tx_hash\":\"commit\\\\value\",\"reveal_tx_hash\":\"reveal\\nvalue\",\"reason_code\":\"reason\\tvalue\",\"run_id\":\"\xe6\xb1\x89\xf0\x9f\x99\x82\"}\n",
    };
    const uint64_t tasks[3] = {0, UINT64_MAX, UINT64_C(9223372036854775808)};
    for (size_t i = 0; i < 3; ++i) {
        size_t length = record(input, sizeof(input), tasks[i], variants[i]);
        require(invoke(path, input, length, result) == 0, "ordinary native Ack append failed");
        int wrote = snprintf((char *)expected + expected_bytes, sizeof(expected) - expected_bytes,
                             "{\"ts_unix_ms\":%" PRIu64 ",\"task_id\":%" PRIu64 ",%s",
                             result[9], tasks[i], tails[i]);
        require(wrote > 0 && (size_t)wrote < sizeof(expected) - expected_bytes &&
                result[2] == (uint64_t)wrote - 1, "native complete serialized extent differs");
        expected_bytes += (size_t)wrote;
        read_exact_file(path, expected, expected_bytes);
        check_unlocked(path);
    }
    struct stat metadata;
    require(stat(path, &metadata) == 0 && S_ISREG(metadata.st_mode) &&
            (metadata.st_mode & 0777) == 0600 && metadata.st_uid == getuid() && metadata.st_nlink == 1,
            "native Ack file metadata differs");

    int fd = open(broken, O_CREAT | O_EXCL | O_WRONLY | O_CLOEXEC, 0600);
    const unsigned char malformed[] = "{\n";
    require(fd >= 0 && write(fd, malformed, sizeof(malformed) - 1) == (ssize_t)(sizeof(malformed) - 1)
            && close(fd) == 0, "create owned malformed history");
    size_t length = record(input, sizeof(input), 7, variants[0]);
    require(invoke(broken, input, length, result) == ((UINT64_C(9) << 32) | 2),
            "malformed history did not preserve original EOF-object failure");
    require(result[15] == 3 && result[16] == 2 && result[17] == 2,
            "complete history JSON diagnostic differs");
    read_exact_file(broken, malformed, sizeof(malformed) - 1);
    check_unlocked(broken);

    unsigned char probe[160], before_probe[160], byte = 0;
    memset(probe, 0xa7, sizeof(probe));
    memcpy(before_probe, probe, sizeof(probe));
    require(trnm_worker_journal_append_ack_v1(NULL, 1, &byte, 0, probe) == ((UINT64_C(4) << 32) | 1)
            && !memcmp(probe, before_probe, sizeof(probe)), "initial ABI refusal mutated the result");
    puts("{\"status\":\"PASS\",\"real_clock_ack_operations\":4,\"complete_file_bytes\":true,"
         "\"input_preserved\":true,\"result_canaries\":true,\"all_option_states\":true,"
         "\"live_lock_released\":true,\"invalid_history_preserved\":true,"
         "\"abi_refusal_unchanged\":true,\"no_runtime_observer\":true}");
    return 0;
}
