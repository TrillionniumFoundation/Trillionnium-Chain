/* Disposable observed profile only. No SQLite requests, reply edits or policy. */
#define _GNU_SOURCE
#include <fcntl.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/stat.h>
#include <sqlite3.h>

extern const sqlite3_io_methods posixIoMethods;
extern uint64_t trnm_io_witness_layout(int opcode);

static uint64_t word(const unsigned char *src) {
    uint64_t x = 0;
    for (unsigned i = 0; i < 8; ++i) x |= ((uint64_t)src[i]) << (8*i);
    return x;
}

static int obs_fd(const char *env) {
    const char *s = getenv(env);
    if (!s || !*s) return -1;
    unsigned x = 0;
    for (; *s; ++s) {
        if (*s < '0' || *s > '9' || x > 6553) return -1;
        x = x * 10U + (unsigned)(*s - '0');
    }
    return x > 65535U ? -1 : (int)x;
}

static int identity(int fd, uint64_t *out) {
    struct stat st;
    if (fd < 0 || fstat(fd, &st) || !S_ISREG(st.st_mode) || !st.st_ino)
        return 0;
    out[0] = (uint64_t)st.st_dev;
    out[1] = (uint64_t)st.st_ino;
    return 1;
}

static int actual(sqlite3 *db) {
    sqlite3_file *file = NULL;
    if (!db || sqlite3_file_control(db, "main", SQLITE_FCNTL_FILE_POINTER, &file) != SQLITE_OK
            || !file || file->pMethods != &posixIoMethods)
        return -1;
    uint64_t size = trnm_io_witness_layout(7);
    uint64_t vfs_at = trnm_io_witness_layout(10), fd_at = trnm_io_witness_layout(11);
    sqlite3_vfs *vfs = NULL;
    int fd = -1;
    if (size != 120 || vfs_at != 8 || fd_at != 24) return -1;
    memcpy(&vfs, (const unsigned char *)file + vfs_at, sizeof(vfs));
    memcpy(&fd, (const unsigned char *)file + fd_at, sizeof(fd));
    return vfs == sqlite3_vfs_find("unix") ? fd : -1;
}

__attribute__((visibility("hidden")))
void trnm_pair_custody_observe(uint64_t action, uint64_t phase, uint64_t op,
                               uint64_t size, const unsigned char *reply) {
    static sqlite3 *db;
    int trace = obs_fd("TRNM_GHO_CUSTODY_TRACE_FD");
    if (trace < 0) return;
    if (size != 24) return;
    if (action == 1 && phase == 1 && op == 2 && word(reply) == 0)
        db = (sqlite3 *)(uintptr_t)word(reply + 8);
    if (action == 5 && phase == 23 && op == 3)
        db = NULL; /* the provider has already physically closed it */
    int boundary = (action == 2 && phase == 16 && op == 5) ||
                   (action == 4 && phase == 31 && op == 5) ||
                   (action == 4 && phase == 32 && op == 7);
    if (!boundary) return;
    uint64_t words[12] = {action, phase, op, word(reply), (uint64_t)(uintptr_t)db};
    const char *path = getenv("TRNM_GHO_CUSTODY_PATH");
    int current = path ? open(path, O_PATH | O_NOFOLLOW | O_CLOEXEC) : -1;
    words[5] = (uint64_t)(identity(obs_fd("TRNM_GHO_CUSTODY_ANCHOR"), words+6) &&
                         identity(actual(db), words+8) && identity(current, words+10));
    if (current >= 0) close(current);
    /* One 96-byte record to a private fixture file. Failed writing or
     * failed sampling can only remove evidence; never changes decisions. */
    (void)write(trace, words, sizeof(words));
}
