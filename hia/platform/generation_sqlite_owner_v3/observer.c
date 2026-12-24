/* Test-only physical observer. It never modifies a native request or response.
 * The plain artifact does not contain this observer or its environment inputs. */
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <signal.h>
#include <stdint.h>
#include <stdlib.h>
#include <unistd.h>

static unsigned option(const char *name) {
    const char *raw = getenv(name);
    if (!raw || !*raw) return 0;
    char *end = NULL;
    unsigned long value = strtoul(raw, &end, 10);
    if (*end || value > 65535) _exit(120);
    return (unsigned)value;
}

static void exact(int fd, const unsigned char *raw, size_t length) {
    while (length) {
        const ssize_t sent = write(fd, raw, length);
        if (sent < 0 && errno == EINTR) continue;
        if (sent <= 0) _exit(121);
        raw += sent;
        length -= (size_t)sent;
    }
}

__attribute__((visibility("hidden")))
void trnm_generation_owner_v3_observe(uint64_t action, uint64_t phase, uint64_t op,
                                   uint64_t size, const unsigned char *response) {
    uint64_t code = 0;
    for (unsigned i = 0; i < 8; i++) code |= (uint64_t)response[i] << (8 * i);
    const uint64_t words[] = {action, phase, op, size, code};
    const unsigned trace = option("TRNM_GHO_TRACE_FD");
    if (trace) exact((int)trace, (const unsigned char *)words, sizeof(words));
    const unsigned gate = option("TRNM_GHO_GATE_FD");
    if (gate && action == option("TRNM_GHO_GATE_ACTION") && phase == option("TRNM_GHO_GATE_PHASE")) {
        unsigned char byte = 0;
        ssize_t received;
        do received = read((int)gate, &byte, 1); while (received < 0 && errno == EINTR);
        if (received != 1 || byte != 'G') _exit(122);
    }
    if (action == option("TRNM_GHO_KILL_ACTION") && phase == option("TRNM_GHO_KILL_PHASE")) {
        if (kill(getpid(), SIGKILL)) _exit(123);
        _exit(124);
    }
}
