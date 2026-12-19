#ifndef TRNM_WORKER_JOURNAL_WRITE_V1_H
#define TRNM_WORKER_JOURNAL_WRITE_V1_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

/* Linux x86-64 GNU/System V ABI. Both borrowed spans must remain live and
 * unchanged for the entire synchronous call. A null pointer is admitted only
 * for an empty span; lengths must not exceed INT64_MAX. The path is arbitrary
 * Unix bytes: no UTF-8 conversion, locale normalization or host-language proxy.
 * This function changes the actual filesystem and may block for real entropy,
 * writes, metadata or sync. A successful call has replaced and synchronized the
 * file and synchronized its selected parent directory. A later-stage error can
 * occur after rename; the destination is not rolled back.
 */
uint64_t trnm_worker_journal_atomic_write_v1(
    const unsigned char *path, uint64_t path_length,
    const unsigned char *bytes, uint64_t bytes_length);

/* status == 0 means success. Otherwise high32 is the category and low32 is
 * the original errno, semantic reason or getrandom internal error identifier.
 * 1: std::io errno; 3: semantic (3 named not regular, 4 inode replaced,
 * 6 embedded NUL, 11 missing filename, 12 WriteZero); 4: invalid ABI, low0;
 * 5: native mapping/capacity errno (allocation strategy is explicitly scoped);
 * 7: getrandom OS errno, wrapped by original snapshot-entropy context;
 * 8: getrandom internal error 65537/65538. This does not falsely expose a
 * typed getrandom error through the original anyhow string context.
 * Original allocation/panic/unwind diagnostics are outside this private ABI.
 */
#ifdef __cplusplus
}
#endif
#endif
