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
    int wal_anchor;
    int shm_anchor;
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
            c->wal_anchor = c->shm_anchor = -1;
            return c;
        }
    }
    free(c);
    close(fd);
    return NULL;
}

static void release_sidecars(Custody *c) {
    if (c->wal_anchor >= 0) close(c->wal_anchor);
    if (c->shm_anchor >= 0) close(c->shm_anchor);
    c->wal_anchor = c->shm_anchor = -1;
}

int trnm_custody_db_close(Custody *c) {
    if (!c || !c->db) return SQLITE_MISUSE;
    int rc = sqlite3_close(c->db);
    if (rc == SQLITE_OK) {
        c->db = NULL;
        release_sidecars(c);
    }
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
    release_sidecars(c);
    close(c->anchor);
    free(c->path);
    free(c);
}

/* Sample the actual open handle. FILE_POINTER yields sqlite3_file, not a
 * pathname. Cast only the proven concrete implementation from this TU. */
static unixFile *actual_db_file(sqlite3 *db) {
    sqlite3_file *fd = NULL;
    if (!db || sqlite3_file_control(db, "main", SQLITE_FCNTL_FILE_POINTER, &fd)
                   != SQLITE_OK || !fd || fd->pMethods != &posixIoMethods)
        return NULL;
    unixFile *u = (unixFile *)fd;
    if (u->pVfs != sqlite3_vfs_find("unix")) return NULL;
    return u;
}

/* Output fields are uninterpreted kernel observations. No comparison,
 * publication, SQLite writes, or recovery/retry policy is implemented here. */
int trnm_custody_sample(Custody *c, uint64_t out[6]) {
    if (!c || !out) return 0;
    uint64_t rows[6];
    unixFile *db = actual_db_file(c->db);
    if (!db || !sample_fd(c->anchor, rows) || !sample_fd(db->h, rows+2))
        return 0;
    int current = path_anchor(c->path);
    if (current < 0) return 0;
    int ok = sample_fd(current, rows+4);
    if (close(current) || !ok) return 0;
    memcpy(out, rows, sizeof(rows));
    return 1;
}


/* Fixed, independent O_PATH custody of existing sidecars. Do not create
 * them, or close an ordinary I/O descriptor on their inodes. */
static int current_sidecar(Custody *c, const char suffix[5]) {
    char path[517];
    size_t n = strlen(c->path);
    memcpy(path, c->path, n);
    memcpy(path + n, suffix, 5);
    return path_anchor(path);
}

static int sample_current(Custody *c, const char suffix[5], uint64_t out[2]) {
    int fd = current_sidecar(c, suffix);
    if (fd < 0) return 0;
    int ok = sample_fd(fd, out);
    return close(fd) == 0 && ok;
}

/* No write or snapshot change; publish raw metadata only once the bounded
 * statement has produced one typed row and actually finalized. */
static int read_event_head(sqlite3 *db, uint8_t out[40]) {
    sqlite3_stmt *query = NULL;
    uint8_t head[40];
    int ok = sqlite3_prepare_v2(db, "SELECT sequence,root FROM native_generation_meta_v2 WHERE singleton=1",
                              -1, &query, NULL) == SQLITE_OK
      && sqlite3_step(query) == SQLITE_ROW
      && sqlite3_column_type(query, 0) == SQLITE_INTEGER
      && sqlite3_column_int64(query, 0) >= 0
      && sqlite3_column_type(query, 1) == SQLITE_BLOB
      && sqlite3_column_bytes(query, 1) == 32;
    if (ok) {
        uint64_t sequence = (uint64_t)sqlite3_column_int64(query, 0);
        const void *root = sqlite3_column_blob(query, 1);
        if (root) {
            for (int i = 0; i < 8; i++) head[7-i] = (uint8_t)(sequence >> (8*i));
            memcpy(head+8, root, 32);
            ok = sqlite3_step(query) == SQLITE_DONE;
        } else {
            ok = 0;
        }
    }
    int finalized = sqlite3_finalize(query);
    if (!ok || finalized != SQLITE_OK || sqlite3_txn_state(db, "main") != SQLITE_TXN_READ)
        return 0;
    memcpy(out, head, sizeof(head));
    return 1;
}

/* Begin a real read transaction while the existing sidecars are anchored.
 * The raw event-head bytes do not produce the original V3 recovery digest. */
int trnm_custody_hold_sidecars(Custody *c, uint8_t out[40]) {
    if (!c || !out || !c->db || c->wal_anchor >= 0 || c->shm_anchor >= 0
        || !sqlite3_get_autocommit(c->db) || sqlite3_db_readonly(c->db, "main") != 1)
        return 0;
    int wal = current_sidecar(c, "-wal"), shm = current_sidecar(c, "-shm");
    uint64_t identity[2];
    if (!sample_fd(wal, identity) || !sample_fd(shm, identity)
        || sqlite3_exec(c->db, "BEGIN", NULL, NULL, NULL) != SQLITE_OK)
        goto refuse;
    if (!read_event_head(c->db, out)) {
        sqlite3_exec(c->db, "ROLLBACK", NULL, NULL, NULL);
        goto refuse;
    }
    c->wal_anchor = wal;
    c->shm_anchor = shm;
    return 1;
refuse:
    if (wal >= 0) close(wal);
    if (shm >= 0) close(shm);
    return 0;
}

static int anchored_read(const Custody *c) {
    return c && c->db && c->wal_anchor >= 0 && c->shm_anchor >= 0
        && sqlite3_txn_state(c->db, "main") == SQLITE_TXN_READ;
}

int trnm_custody_read_head(Custody *c, uint8_t out[40]) {
    return out && anchored_read(c) && read_event_head(c->db, out);
}

/* Real read COMMIT releases these ephemeral anchor roles. No write owner
 * or cross-transaction authority can be obtained from this result. */
int trnm_custody_end_read(Custody *c) {
    if (!anchored_read(c) || sqlite3_exec(c->db, "COMMIT", NULL, NULL, NULL) != SQLITE_OK
        || sqlite3_txn_state(c->db, "main") != SQLITE_TXN_NONE || !sqlite3_get_autocommit(c->db))
        return 0;
    release_sidecars(c);
    return 1;
}

typedef struct {
    unixFile *main_file;
    unixFile *wal_file;
    unixShmNode *shm_node;
    Wal *wal;
} ReadWal;

static int active_wal(Custody *c, ReadWal *out) {
    if (!anchored_read(c)) return 0;
    unixFile *main = actual_db_file(c->db);
    Btree *tree = c->db->aDb[0].pBt;
    if (!main || !tree || !main->pShm || !main->pShm->pShmNode) return 0;
    Pager *pager = sqlite3BtreePager(tree);
    Wal *wal = pager->pWal;
    unixShmNode *shm = main->pShm->pShmNode;
    if (!wal || wal->readLock < 0 || wal->readLock >= WAL_NREADER
        || wal->pDbFd != (sqlite3_file *)main
        || wal->pVfs != main->pVfs || shm->pInode != main->pInode
        || !wal->pWalFd || wal->pWalFd->pMethods != &nolockIoMethods)
        return 0;
    unixFile *wf = (unixFile *)wal->pWalFd;
    if (wf->pVfs != main->pVfs || !(wf->ctrlFlags & UNIXFILE_NOLOCK)) return 0;
    *out = (ReadWal){.main_file=main, .wal_file=wf, .shm_node=shm, .wal=wal};
    return 1;
}

/* Positive observations come from the actual ordinary read transaction,
 * with the connection's own active VFS shared lock, not reconstructed
 * checkpoint progress or a claim about an independent process. */
int trnm_custody_read_wal_mark(Custody *c, uint64_t out[2]) {
    ReadWal state;
    if (!out || !active_wal(c, &state)) return 0;
    int lock = state.wal->readLock;
    if (!(state.main_file->pShm->sharedMask & (1u << WAL_READ_LOCK(lock))))
        return 0;
    uint64_t row[2] = {(uint64_t)lock, (uint64_t)state.wal->hdr.mxFrame};
    memcpy(out, row, sizeof(row));
    return 1;
}

/* The ordinary held reader must actually reference the live WAL
 * generation. Read its descriptor via the pinned real VFS, verify the
 * original header checksum and cached salts, and publish only raw bytes. */
int trnm_custody_read_wal_header(Custody *c, uint8_t out[WAL_HDRSIZE]) {
    ReadWal state;
    if (!out || !active_wal(c, &state) || state.wal->readLock < 1
        || !state.wal->hdr.mxFrame
        || !(state.main_file->pShm->sharedMask & (1u << WAL_READ_LOCK(state.wal->readLock))))
        return 0;
    _Alignas(4) uint8_t raw[WAL_HDRSIZE];
    if (sqlite3OsRead((sqlite3_file *)state.wal_file, raw, sizeof(raw), 0) != SQLITE_OK)
        return 0;
    uint32_t magic = sqlite3Get4byte(raw);
    uint32_t pages = sqlite3Get4byte(raw+8);
    if ((magic & 0xfffffffeu) != WAL_MAGIC || sqlite3Get4byte(raw+4) != WAL_MAX_VERSION
        || pages < 512 || pages > SQLITE_MAX_PAGE_SIZE || (pages & (pages-1))
        || (magic & 1u) != state.wal->hdr.bigEndCksum
        || memcmp(raw+16, state.wal->hdr.aSalt, 8))
        return 0;
    uint32_t sums[2];
    walChecksumBytes((magic & 1u) == SQLITE_BIGENDIAN, raw, WAL_HDRSIZE-8, 0, sums);
    if (sums[0] != sqlite3Get4byte(raw+24) || sums[1] != sqlite3Get4byte(raw+28))
        return 0;
    memcpy(out, raw, sizeof(raw));
    return 1;
}

/* Observe main, WAL and shared memory from actual live SQLite objects,
 * not from a pathname stat or the pager's rollback journal fallback.
 * Single-threaded, fixed-TU use only; no pointers or fds are exposed. */
int trnm_custody_sample_sidecars(Custody *c, uint64_t out[18]) {
    ReadWal state;
    if (!out || !active_wal(c, &state)) return 0;
    uint64_t rows[18];
    if (!trnm_custody_sample(c, rows)
        || !sample_fd(c->wal_anchor, rows+6) || !sample_fd(state.wal_file->h, rows+8)
        || !sample_current(c, "-wal", rows+10)
        || !sample_fd(c->shm_anchor, rows+12) || !sample_fd(state.shm_node->hShm, rows+14)
        || !sample_current(c, "-shm", rows+16))
        return 0;
    memcpy(out, rows, sizeof(rows));
    return 1;
}
