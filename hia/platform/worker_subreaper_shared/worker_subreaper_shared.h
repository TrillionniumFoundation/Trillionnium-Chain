#ifndef TRNM_WORKER_SUBREAPER_SHARED_H
#define TRNM_WORKER_SUBREAPER_SHARED_H
#include <stdint.h>
#include <stddef.h>

/* Linux x86-64 System V entry offsets inside one held, source-verified image.
 * Map bytes [0,36864) RX and bytes [36864,40960) RW, never RWX. The single
 * private writable page belongs to this process-wide owner instance. It must
 * not be reset, copied into another live owner, or unmapped while calls run.
 * Fork inherits its completed Once exactly like the retained Rust static.
 */
#define TRNM_SHARED_INSTALL_IMAGE_BYTES 40960u
#define TRNM_SHARED_INSTALL_WRITABLE_OFFSET 36864u
#define TRNM_SHARED_INSTALL_ENTRY (232u + 0x200u)
#define TRNM_SHARED_SNAPSHOT_ENTRY (232u + 0x600u)
#define TRNM_SHARED_RELEASE_ENTRY (232u + 0x700u)
#define TRNM_SHARED_RESULT_BYTES 128u

/* install returns an exclusive opaque result handle, or a raw negative mmap
 * errno encoded as uintptr_t. Semantic install failure is recorded in a live
 * result and still requires release. snapshot requires a valid exclusive live
 * handle and 128 writable nonoverlapping output bytes. release returns the
 * actual munmap result; on refusal the exclusive handle remains live.
 * No forged, stale, aliased, or double-released handles are admitted by this
 * unsafe private ABI. The result bytes are observations, never an authority
 * to signal/reap a process or a supplied claim used by an operation.
 */
typedef uintptr_t (*trnm_shared_install_fn)(void);
typedef int64_t (*trnm_shared_snapshot_fn)(uintptr_t, uint8_t[TRNM_SHARED_RESULT_BYTES]);
typedef int64_t (*trnm_shared_release_fn)(uintptr_t);
static inline int trnm_shared_result_is_errno(uintptr_t value) {
    return value >= (uintptr_t)-4095;
}
#endif
