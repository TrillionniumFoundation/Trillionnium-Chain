#ifndef TRNM_EXECUTOR_PROFILE_NATIVE_V1_H
#define TRNM_EXECUTOR_PROFILE_NATIVE_V1_H
#include <stddef.h>
#include <stdint.h>
#if defined(__cplusplus)
extern "C" {
#endif
/* Linux x86-64 Selfhost u32 ABI. All spans must be live, disjoint and
 * non-null even at zero length. Byte alignment suffices. No pointer escapes. */
uint32_t trnm_executor_profile_aarch64_hia_v1(const uint8_t *input, size_t input_bytes,
                                    uint8_t *output, size_t output_bytes,
                                    uint8_t *scratch, size_t scratch_bytes);
enum trnm_executor_profile_status {
    TRNM_EXECUTOR_PROFILE_OK = 0,
    TRNM_EXECUTOR_PROFILE_FRAME = 1,
    TRNM_EXECUTOR_PROFILE_MAGIC = 2,
    TRNM_EXECUTOR_PROFILE_CAPACITY = 3,
    TRNM_EXECUTOR_PROFILE_METRIC = 4,
    TRNM_EXECUTOR_PROFILE_POLICY = 5,
    TRNM_EXECUTOR_PROFILE_OVERFLOW = 6
};
/* Request: exactly 160 bytes; EXPM0001, metric 0..49, policy 0 wrapping
 * or 1 checked, then the 17 original GroupingProfile words (all LE u64,
 * retaining f64 bits for fields 5 and 6). Output >=24, scratch >=2048.
 * Success: EXPMOUT1, metric, exact result word. Metrics 8/16/35/38/39/42/45
 * return integers, 32 returns none/ww/wr/rw/mixed = 0/1/2/3/4, others
 * return binary64 bits. Rejections follow status order and preserve all
 * three spans completely. Success preserves input and output/scratch
 * tails beyond 24/2048. Checked overflow is metric-local: only 14 checks
 * saturating(tx_count-group_count)+retry_fallback, and only 34/37/38..47/49
 * check (ww+wr)+rw. Other metrics accept unrelated sum overflow. */
#if defined(__cplusplus)
}
#endif
#endif
