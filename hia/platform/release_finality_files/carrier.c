/* Private mechanical Linux carrier. The HIA owner controls paths, flags, file
 * types, bounds, read positions, EOF, metadata, close order and publication.
 * No JSON parser, typed-frame construction, hash, signature or verdict exists
 * here. The large raw owner is exposed only to the fixed Selfhost private leaf. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#define PRIVATE __attribute__((visibility("hidden")))
typedef uint64_t native_step(const unsigned char *, uint64_t, unsigned char *,
                             uint64_t, unsigned char *, uint64_t);
extern PRIVATE native_step trnm_finality_files_step;
extern PRIVATE native_step trnm_finality_files_raw;

enum {
    PUBLIC_LIMIT = 1048576, OWNER = 16384, COMMAND = 64, EVENT = 160,
    RAW_LIMIT = 6291488, SCRATCH = 140800, RESULT = 120, RESULT_AT = 14336,
    PENDING = 198, CONTRACT = 39,
};
struct private_buffers {
    unsigned char owner[OWNER], command[COMMAND], event[EVENT];
    unsigned char raw[RAW_LIMIT + 1], result[RESULT], scratch[SCRATCH];
};

_Static_assert(sizeof(struct stat) == 144, "Linux x86-64 stat layout required");
_Static_assert(offsetof(struct stat, st_mode) == 24, "stat mode offset");
_Static_assert(offsetof(struct stat, st_size) == 48, "stat size offset");
_Static_assert(offsetof(struct stat, st_atim) == 72, "stat atime offset");
_Static_assert(offsetof(struct stat, st_mtim) == 88, "stat mtime offset");
_Static_assert(offsetof(struct stat, st_ctim) == 104, "stat ctime offset");

#ifdef TRNM_FINALITY_FILE_OBSERVER
extern PRIVATE int trnm_file_openat(int, const char *, int, unsigned);
extern PRIVATE int trnm_file_fstat(int, struct stat *);
extern PRIVATE ssize_t trnm_file_read(int, void *, size_t);
extern PRIVATE int trnm_file_close(int);
extern PRIVATE void trnm_file_begin(void);
extern PRIVATE void trnm_file_finish(uint64_t);
extern PRIVATE void trnm_file_leaf(uint64_t, uint64_t);
extern PRIVATE int trnm_file_owner_extent(void);
#define openat trnm_file_openat
#define fstat trnm_file_fstat
#define read trnm_file_read
#define close trnm_file_close
#endif

static uint64_t word(const unsigned char *p) {
    uint64_t v = 0;
    for (size_t i = 0; i < 8; i++) v |= (uint64_t)p[i] << (8 * i);
    return v;
}
static void put(unsigned char *p, uint64_t v) {
    for (size_t i = 0; i < 8; i++) p[i] = (unsigned char)(v >> (8 * i));
}
static int range(uint64_t at, uint64_t n, uint64_t cap) {
    return at <= cap && n <= cap - at;
}

static uint64_t execute(struct private_buffers *b, const unsigned char *input,
                        uint64_t length, int *held) {
    const unsigned char *event = input;
#ifdef TRNM_FINALITY_FILE_OBSERVER
    if (trnm_file_owner_extent()) {
        /* Actual allocated bytes, not a forged extent: Direct must return its
         * real high-word ABI refusal before entering the HIA owner. */
        event = b->raw;
        length = PUBLIC_LIMIT + 1;
    }
#endif
    /* Every successful read advances at least one byte; HIA allows eight
     * interrupted attempts per position. This is a transport bound, covering
     * all three full 2 MiB files even when every real read returns one byte. */
    const uint64_t calls = 3ULL * (2097152ULL + 1) * 9 + 64;
    for (uint64_t i = 0; i < calls; i++) {
        const uint64_t native = trnm_finality_files_step(
            event, length, b->command, COMMAND, b->owner, OWNER);
        /* Direct's byte wrapper packs ABI refusal in the high word. Preserve
         * that whole value; truncation could turn an ABI failure into success. */
        if (native >> 32) return native;
        if (native != PENDING) return native;
        const uint64_t op = word(b->command), a = word(b->command + 8);
        const uint64_t offset = word(b->command + 16), n = word(b->command + 24);
        memset(b->event, 0, sizeof(b->event));
        int64_t result = -1;
        errno = 0;
        if (op == 1) {
            if (*held != -1 || !offset || !range(a, offset, OWNER) ||
                b->owner[a + offset - 1] != 0 || n > INT32_MAX ||
                (n & (O_ACCMODE | O_CREAT | O_TRUNC)) != O_RDONLY)
                return CONTRACT;
            result = openat(AT_FDCWD, (const char *)b->owner + a, (int)n, 0);
            if (result >= 0) *held = (int)result;
        } else if (op == 2) {
            if (*held < 0 || a != (uint64_t)*held || offset || n) return CONTRACT;
            struct stat observed;
            memset(&observed, 0, sizeof(observed));
            result = fstat(*held, &observed);
            memcpy(b->event + 16, &observed, sizeof(observed));
        } else if (op == 3) {
            if (*held < 0 || a != (uint64_t)*held || !n || n > 65536 ||
                !range(offset, n, sizeof(b->raw))) return CONTRACT;
            result = read(*held, b->raw + offset, (size_t)n);
        } else if (op == 4) {
            if (*held < 0 || a != (uint64_t)*held || offset || n) return CONTRACT;
            result = close(*held);
            /* Linux consumes the descriptor even on late close errors. Never
             * retry a numeric descriptor that another thread could reuse. */
            *held = -1;
        } else if (op == 5) {
            if (*held != -1 || a > RAW_LIMIT || a < 32 || offset || n) return CONTRACT;
            memcpy(b->raw, b->command + 32, 32);
            const uint64_t leaf = trnm_finality_files_raw(
                b->raw, a, b->result, RESULT, b->scratch, SCRATCH);
#ifdef TRNM_FINALITY_FILE_OBSERVER
            trnm_file_leaf(a, leaf);
#endif
            if (leaf >> 32) return leaf;
            put(b->event, leaf);
            memcpy(b->event + 16, b->result, RESULT);
            event = b->event;
            length = EVENT;
            continue;
        } else {
            return CONTRACT;
        }
        const int saved_errno = errno;
        put(b->event, (uint64_t)result);
        put(b->event + 8, result < 0 ? (uint64_t)saved_errno : 0);
        event = b->event;
        length = EVENT;
    }
    return CONTRACT;
}

__attribute__((visibility("default")))
uint64_t trnm_release_finality_files_v1(const unsigned char *input, uint64_t length,
                                       unsigned char *output, uint64_t capacity) {
    const uintptr_t x = (uintptr_t)input, y = (uintptr_t)output;
    if (length > PUBLIC_LIMIT || capacity > PUBLIC_LIMIT) return UINT64_C(1) << 32;
    if ((length && !input) || (capacity && !output)) return UINT64_C(2) << 32;
    if (x > UINTPTR_MAX - length || y > UINTPTR_MAX - capacity) return UINT64_C(3) << 32;
    if (length && capacity && !(x + length <= y || y + capacity <= x)) return UINT64_C(4) << 32;
    struct private_buffers *b = calloc(1, sizeof(*b));
    if (!b) return 4;
    /* This is the actual output loan extent, not a caller-supplied decision. */
    put(b->owner + 216, capacity);
    int held = -1;
#ifdef TRNM_FINALITY_FILE_OBSERVER
    trnm_file_begin();
#endif
    uint64_t result = execute(b, input, length, &held);
    if (held != -1) {
        close(held);
        if (result == 0) result = CONTRACT;
    }
    if (result == 0) {
        if (capacity < RESULT) result = CONTRACT;
        else memcpy(output, b->owner + RESULT_AT, RESULT);
    }
#ifdef TRNM_FINALITY_FILE_OBSERVER
    trnm_file_finish(result);
#endif
    volatile unsigned char *erase = (volatile unsigned char *)b;
    for (size_t i = 0; i < sizeof(*b); i++) erase[i] = 0;
    free(b);
    return result;
}
