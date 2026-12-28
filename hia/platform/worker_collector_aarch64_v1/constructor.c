/* Native buffer transport for the unchanged HIA constructors. */
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern uint32_t f0(const unsigned char *, size_t, unsigned char *, size_t,
                   unsigned char *, size_t);

static void require(int condition, const char *message) {
    if (!condition) {
        fprintf(stderr, "constructor transport: %s\n", message);
        exit(1);
    }
}

static void repeated(const unsigned char *data, size_t length,
                     unsigned char expected, const char *message) {
    for (size_t i = 0; i < length; ++i) require(data[i] == expected, message);
}

int main(int argc, char **argv) {
    require(argc == 4, "input, output and expected extent required");
    char *end = NULL;
    errno = 0;
    unsigned long extent = strtoul(argv[3], &end, 10);
    require(errno == 0 && end != argv[3] && *end == '\0' && extent > 0 &&
                extent <= (1UL << 20), "bounded decimal output extent");
    FILE *input = fopen(argv[1], "rb");
    require(input != NULL, "input open");
    require(fseek(input, 0, SEEK_END) == 0, "input extent seek");
    long measured = ftell(input);
    require(measured > 0 && measured <= (1L << 20), "bounded input extent");
    require(fseek(input, 0, SEEK_SET) == 0, "input rewind");
    size_t length = (size_t)measured;
    unsigned char *request = malloc(length + 64);
    unsigned char *retained = malloc(length + 64);
    unsigned char *output = malloc((size_t)extent + 64);
    unsigned char scratch[320];
    require(request != NULL && retained != NULL && output != NULL, "buffers");
    memset(request, 0x6d, length + 64);
    require(fread(request + 32, 1, length, input) == length, "complete input");
    require(fgetc(input) == EOF && !ferror(input) && fclose(input) == 0,
            "input terminal extent");
    memcpy(retained, request, length + 64);
    memset(output, 0xa7, (size_t)extent + 64);
    memset(scratch, 0x5b, sizeof scratch);
    uint32_t returned = f0(request + 32, length, output + 32,
                           (size_t)extent + 32, scratch + 32, 256);
    require(returned == extent, "HIA constructor return extent");
    require(memcmp(request, retained, length + 64) == 0,
            "complete immutable request and guards");
    repeated(output, 32, 0xa7, "output prefix guard");
    repeated(output + 32 + extent, 32, 0xa7, "output suffix guard");
    repeated(scratch, sizeof scratch, 0x5b, "scratch and guards");
    FILE *product = fopen(argv[2], "wbx");
    require(product != NULL, "new output open");
    require(fwrite(output + 32, 1, (size_t)extent, product) == extent &&
                fclose(product) == 0, "complete output write");
    printf("{\"status\":\"PASS\",\"constructor_return\":%u,"
           "\"input_preserved\":true,\"output_guards\":true,"
           "\"scratch_preserved\":true}\n", returned);
    free(output);
    free(retained);
    free(request);
    return 0;
}
