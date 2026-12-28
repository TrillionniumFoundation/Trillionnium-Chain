#define _POSIX_C_SOURCE 200809L
#include "abi.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static unsigned digit(char c) {
    if (c >= '0' && c <= '9') return (unsigned)(c - '0');
    if (c >= 'a' && c <= 'f') return 10u + (unsigned)(c - 'a');
    abort();
}
static void require(int ok) { if (!ok) abort(); }
int main(void) {
    char *line = NULL;
    size_t capacity = 0;
    ssize_t received;
    while ((received = getline(&line, &capacity, stdin)) >= 0) {
        char *sep = strchr(line, ' ');
        require(sep != NULL);
        *sep = 0;
        size_t output_len = (size_t)strtoull(line, NULL, 10);
        char *hex = sep + 1;
        size_t hex_len = (size_t)received - (size_t)(hex - line);
        if (hex_len && hex[hex_len - 1] == '\n') --hex_len;
        require(hex_len % 2 == 0 && hex_len <= 4 * 1024 * 1024 && output_len <= 1024 * 1024);
        size_t input_len = hex_len / 2;
        uint8_t *input = malloc(input_len + 32);
        uint8_t *saved = malloc(input_len + 32);
        uint8_t *output = malloc(output_len + 32);
        uint8_t scratch[45];
        require(input != NULL && saved != NULL && output != NULL);
        memset(input, 0xa7, input_len + 32);
        memset(output, 0xa7, output_len + 32);
        memset(scratch, 0x5a, sizeof scratch);
        for (size_t n = 0; n < input_len; ++n)
            input[n + 16] = (uint8_t)(digit(hex[2*n]) * 16 + digit(hex[2*n+1]));
        memcpy(saved, input, input_len + 32);
        uint32_t code = trnm_mempool_durable_batch_hia_v1(input + 16, input_len,
            output + 16, output_len, scratch + 16, 13);
        require(memcmp(saved, input, input_len + 32) == 0);
        for (size_t n = 0; n < sizeof scratch; ++n) require(scratch[n] == 0x5a);
        for (size_t n = 0; n < 16; ++n)
            require(output[n] == 0xa7 && output[output_len + 16 + n] == 0xa7);
        if (code != 0) for (size_t n = 0; n < output_len; ++n) require(output[n + 16] == 0xa7);
        printf("%u ", (unsigned)code);
        for (size_t n = 0; n < output_len; ++n) printf("%02x", (unsigned)output[n + 16]);
        putchar('\n');
        free(output); free(saved); free(input);
    }
    free(line);
    return ferror(stdin) ? 1 : 0;
}
