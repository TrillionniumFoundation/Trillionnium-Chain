/* Qualification-only physical observation, not a SQLite owner or gate. */
#ifndef TRNM_SQLITE_AMALGAMATION
# error "Pinned amalgamation required"
#endif
#ifdef SQLITE_API
# error "Foreign SQLite API linkage"
#endif
#define SQLITE_API static
#include TRNM_SQLITE_AMALGAMATION
#include <stdint.h>
#include <stddef.h>

#if !defined(__linux__) || !defined(__x86_64__) || !SQLITE_OS_UNIX || OS_VXWORKS
# error "Only the pinned native Linux Unix VFS is qualified"
#endif
#if SQLITE_VERSION_NUMBER != 3054001 || SQLITE_ENABLE_LOCKING_STYLE != 0 || SQLITE_THREADSAFE != 1
# error "Unexpected private SQLite ABI"
#endif
#if defined(SQLITE_TEST) || defined(SQLITE_DEBUG) || defined(SQLITE_DEFAULT_UNIX_VFS) \
 || defined(SQLITE_OMIT_WAL) || defined(SQLITE_ENABLE_SETLK_TIMEOUT)
# error "Unqualified SQLite/VFS configuration"
#endif
_Static_assert(sizeof(dev_t) == 8 && sizeof(ino_t) == 8 &&
               offsetof(unixFile, pMethod) == offsetof(sqlite3_file, pMethods),
               "Unexpected physical identity ABI");

typedef struct {
    int anchor;
    char *path;
    sqlite3 *db;
} Custody;

static int sample_fd(int fd, uint64_t out[2]) {
    struct stat s;
    if (fd < 0 || fstat(fd, &s) || !S_ISREG(s.st_mode) || !s.st_ino)
        return 0;
    out[0] = (uint64_t)s.st_dev;
    out[1] = (uint64_t)s.st_ino;
    return 1;
}

static int path_anchor(const char *path) {
    return open(path, O_PATH | O_NOFOLLOW | O_CLOEXEC);
}

const char *trnm_custody_sourceid(void) {
    return sqlite3_sourceid();
}

const char *trnm_custody_compileoption(int index) {
    return sqlite3_compileoption_get(index);
}

/* Anchor is O_PATH so closing a same-inode anchor cannot remove SQLite's
 * POSIX writer locks. This owner is single-threaded and qualification-only. */
void *trnm_custody_new(const char *path) {
    if (!path || path[0] != '/' || strlen(path) > 512) return NULL;
    int fd = path_anchor(path);
    uint64_t identity[2];
    if (!sample_fd(fd, identity)) {
        if (fd >= 0) close(fd);
        return NULL;
    }
    Custody *c = calloc(1, sizeof(*c));
    if (c) {
        c->path = strdup(path);
        if (c->path) {
            c->anchor = fd;
            return c;
        }
    }
    free(c);
    close(fd);
    return NULL;
}

int trnm_custody_db_close(Custody *c) {
    if (!c || !c->db) return SQLITE_MISUSE;
    int rc = sqlite3_close(c->db);
    if (rc == SQLITE_OK) c->db = NULL;
    return rc;
}

int trnm_custody_db_open(Custody *c) {
    if (!c || c->db) return SQLITE_MISUSE;
    int rc = sqlite3_open_v2(c->path, &c->db,
                            SQLITE_OPEN_READONLY | SQLITE_OPEN_NOFOLLOW, "unix");
    if (rc != SQLITE_OK && c->db) {
        sqlite3_close(c->db);
        c->db = NULL;
    }
    return rc;
}

void trnm_custody_free(Custody *c) {
    if (!c) return;
    if (c->db) sqlite3_close_v2(c->db);
    close(c->anchor);
    free(c->path);
    free(c);
}

/* Sample the actual open handle. FILE_POINTER yields sqlite3_file, not a
 * pathname. Cast only the proven concrete implementation from this TU. */
static int actual_db_fd(sqlite3 *db) {
    sqlite3_file *fd = NULL;
    if (!db || sqlite3_file_control(db, "main", SQLITE_FCNTL_FILE_POINTER, &fd)
                   != SQLITE_OK || !fd || fd->pMethods != &posixIoMethods)
        return -1;
    unixFile *u = (unixFile *)fd;
    if (u->pVfs != sqlite3_vfs_find("unix")) return -1;
    return u->h;
}

/* Output fields are uninterpreted kernel observations. No comparison,
 * publication, SQLite writes, or recovery/retry policy is implemented here. */
int trnm_custody_sample(Custody *c, uint64_t out[6]) {
    if (!c || !out) return 0;
    uint64_t rows[6];
    if (!sample_fd(c->anchor, rows) || !sample_fd(actual_db_fd(c->db), rows+2))
        return 0;
    int current = path_anchor(c->path);
    if (current < 0) return 0;
    int ok = sample_fd(current, rows+4);
    if (close(current) || !ok) return 0;
    memcpy(out, rows, sizeof(rows));
    return 1;
}
