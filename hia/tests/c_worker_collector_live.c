#define _GNU_SOURCE 1
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

/* Ordinary C consumer of the real borrowed HIA ABI. No round is recorded or
 * supplied in advance: each requested host operation runs before continuation. */
extern uint64_t f0(const void *, uint64_t, void *, uint64_t, void *, uint64_t);

static uint64_t now_ns(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) abort();
    return (uint64_t)t.tv_sec * UINT64_C(1000000000) + (uint64_t)t.tv_nsec;
}

static void sleep_ns(uint64_t ns) {
    struct timespec t = { .tv_sec = (time_t)(ns / UINT64_C(1000000000)),
                          .tv_nsec = (long)(ns % UINT64_C(1000000000)) };
    while (nanosleep(&t, &t) && errno == EINTR) {}
}

static void write_all(int fd, const unsigned char *data, size_t count) {
    while (count) {
        ssize_t n = write(fd, data, count);
        if (n > 0) { data += n; count -= (size_t)n; }
        else if (n < 0 && errno == EINTR) continue;
        else _exit(81);
    }
}

static bool drain(int *fd, size_t *count, size_t *remaining, unsigned char want) {
    if (*fd < 0) return false;
    bool progress = false;
    unsigned char buffer[8192];
    for (unsigned attempt = 0; attempt < 8; ++attempt) {
        ssize_t n = read(*fd, buffer, sizeof(buffer));
        if (n == 0) { close(*fd); *fd = -1; return true; }
        if (n > 0) {
            if ((size_t)n > *remaining) abort();
            for (ssize_t j = 0; j < n; ++j) if (buffer[j] != want) abort();
            *remaining -= (size_t)n;
            *count += (size_t)n;
            progress = true;
        } else if (errno == EAGAIN || errno == EWOULDBLOCK) break;
        else if (errno != EINTR) abort();
    }
    return progress;
}

static int scenario(unsigned mode) {
    int out[2], err[2];
    if (pipe(out) || pipe(err)) return 82;
    uint64_t started = now_ns();
    pid_t child = fork();
    if (child < 0) return 83;
    if (child == 0) {
        close(out[0]); close(err[0]);
        if (setpgid(0, 0)) _exit(84);
        if (mode == 1) sleep_ns(UINT64_C(1000000000));
        else {
            unsigned char data[8192];
            if (mode == 2) sleep_ns(UINT64_C(25000000));
            for (unsigned i = 0; i < 20; ++i) {
                memset(data, 'o', sizeof(data)); write_all(out[1], data, sizeof(data));
                memset(data, 'e', sizeof(data)); write_all(err[1], data, sizeof(data));
            }
        }
        close(out[1]); close(err[1]); _exit(0);
    }
    close(out[1]); close(err[1]);
    if (setpgid(child, child) && errno != EACCES) return 85;
    if (fcntl(out[0], F_SETFL, fcntl(out[0], F_GETFL) | O_NONBLOCK) ||
        fcntl(err[0], F_SETFL, fcntl(err[0], F_GETFL) | O_NONBLOCK)) return 86;
    uint64_t frame[11] = {0}, reply[3] = {0}, scratch[2] = {UINT64_C(0xdeadbeef), 17};
    memcpy(&frame[0], "WCOLL01\0", 8);
    frame[1] = 5;
    frame[2] = mode == 1 ? 0 : 2;
    frame[3] = mode == 1 ? 20000000 : 0;
    frame[8] = frame[9] = 1;
    size_t out_count = 0, err_count = 0, remaining = 8u * 1024u * 1024u;
    unsigned actions[9] = {0};
    bool completed = false, timeout = false;
    for (unsigned calls = 0; calls < 100000; ++calls) {
        reply[2] = UINT64_C(0x1122334455667788);
        if (f0(frame, sizeof(frame), reply, sizeof(reply), scratch, sizeof(scratch)) ||
            reply[2] != UINT64_C(0x1122334455667788) ||
            scratch[0] != UINT64_C(0xdeadbeef) || scratch[1] != 17 || reply[0] > 8) abort();
        ++actions[reply[0]];
        switch (reply[0]) {
        case 0: case 7: {
            uint64_t elapsed = now_ns() - started;
            frame[4] = elapsed / UINT64_C(1000000000);
            frame[5] = elapsed % UINT64_C(1000000000);
            frame[1] = reply[0] == 0 ? 0 : 4;
            break;
        }
        case 1: timeout = true; goto finished;
        case 2:
            if (frame[1] != 0) abort();
            frame[6] = drain(&out[0], &out_count, &remaining, 'o');
            frame[8] = out[0] >= 0; frame[1] = 1; break;
        case 3:
            if (frame[1] != 1) abort();
            frame[7] = drain(&err[0], &err_count, &remaining, 'e');
            frame[9] = err[0] >= 0; frame[1] = 2; break;
        case 4: {
            if (frame[1] != 2) abort();
            siginfo_t info = {0};
            int result = waitid(P_PID, (id_t)child, &info, WEXITED | WNOHANG | WNOWAIT);
            frame[10] = result ? (uint64_t)(-(int64_t)errno) : (uint64_t)(info.si_pid != 0);
            frame[1] = 3; break;
        }
        case 5: completed = true; goto finished;
        case 6: abort();
        case 8:
            if (frame[1] != 4 || reply[1] > 1000000) abort();
            sleep_ns(reply[1]); frame[1] = 5; break;
        }
    }
    abort();
finished:
    if (kill(-child, SIGKILL) && errno != ESRCH) abort();
    if (out[0] >= 0) close(out[0]);
    if (err[0] >= 0) close(err[0]);
    int status = 0;
    while (waitpid(child, &status, 0) < 0) if (errno != EINTR) abort();
    if (mode == 1) {
        if (!timeout || completed || out_count || err_count || !actions[8]) return 87;
    } else if (!completed || timeout || out_count != 20u * 8192u || err_count != out_count ||
               actions[2] != actions[3] || actions[3] != actions[4] ||
               (mode == 2 && !actions[8]) || !WIFEXITED(status) || WEXITSTATUS(status)) return 88;
    printf("{\"mode\":%u,\"completed\":%s,\"timeout\":%s,\"stdout\":%zu,"
           "\"stderr\":%zu,\"drain_rounds\":%u,\"sleeps\":%u}\n", mode,
           completed ? "true" : "false", timeout ? "true" : "false",
           out_count, err_count, actions[2], actions[8]);
    return 0;
}

int main(void) {
    for (unsigned mode = 0; mode < 3; ++mode) {
        int result = scenario(mode);
        if (result) return result;
    }
    return 0;
}
