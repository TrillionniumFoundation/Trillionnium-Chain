/* argv transport only; the private HIA owner admits paths and file contents.
 * Success emits one fixed 128-byte record: u64 status zero followed by result.
 * Refusal emits only its full u64 status. No partial verified value is emitted. */
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>

extern uint64_t trnm_release_finality_files_v1(const unsigned char *, uint64_t,
                                             unsigned char *, uint64_t);
static void put(unsigned char *p, uint64_t v) {
    for (size_t i = 0; i < 8; i++) p[i] = (unsigned char)(v >> (8 * i));
}
int main(int argc, char **argv) {
    unsigned char frame[12317], result[128];
    size_t length = 0;
    memset(frame, 0, sizeof(frame));
    memset(result, 0, sizeof(result));
    if (argc == 4) {
        size_t sizes[3];
        size_t total = 32;
        for (size_t i = 0; i < 3; i++) {
            sizes[i] = strlen(argv[i + 1]);
            if (sizes[i] > sizeof(frame) - total) { total = 0; break; }
            total += sizes[i];
        }
        if (total) {
            memcpy(frame, "RLFP0001", 8);
            size_t at = 32;
            for (size_t i = 0; i < 3; i++) {
                put(frame + 8 + 8 * i, sizes[i]);
                memcpy(frame + at, argv[i + 1], sizes[i]);
                at += sizes[i];
            }
            length = total;
        }
    }
    const uint64_t status = trnm_release_finality_files_v1(frame, length, result + 8, 120);
    put(result, status);
    const size_t size = status == 0 ? sizeof(result) : 8;
    /* 128 bytes fits PIPE_BUF. A short/failed output syscall is reported as a
     * transport failure; ordinary files/sockets are not transactionally atomic. */
    ssize_t wrote;
    do { wrote = write(STDOUT_FILENO, result, size); } while (wrote < 0 && errno == EINTR);
    return wrote == (ssize_t)size ? (status == 0 ? 0 : 1) : 74;
}
