#ifndef TRNM_GENERATION_SQLITE_PREPARE_OWNER_V21_H
#define TRNM_GENERATION_SQLITE_PREPARE_OWNER_V21_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Trusted live Node owner capability; never serialized into the request.
 * Return the full actual response extent. Owner errors are an 8-byte nonzero
 * status; successful clock/funding/claim responses retain the v10 wire.
 * The context and callback remain valid exclusively for this synchronous call.
 */
typedef uint64_t (*trnm_generation_node_call_v12)(
    void *context, uint64_t action,
    const unsigned char *request, uint64_t request_length,
    unsigned char *response, uint64_t response_capacity);
/* Linux x86_64 SysV. Success publishes record ID32 + invocation sequence8/root32.
 * Every other return preserves the entire caller output. Capture is private.
 */
uint64_t trnm_generation_sqlite_fenced_prepare_v21(
    const unsigned char *input, uint64_t input_length,
    unsigned char *output, uint64_t output_capacity,
    void *node_context, trnm_generation_node_call_v12 node_call);
#ifdef __cplusplus
}
#endif
#endif
