/* Qualification-only transparent observer of the unmodified, actual original
 * wait4 owner. The linker wrapper always delegates to the real kernel wait.
 * It does not substitute status, timing, or rusage for the original. */
#include "retained_original.c"
#include <assert.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/prctl.h>

extern uint64_t wait4_kind(uint64_t expected, uint64_t live_result, uint64_t status);
extern uint64_t wait4_time_us(uint64_t sec, uint64_t us);
extern pid_t __real_wait4(pid_t pid, int *status, int options, struct rusage *usage);
struct observations {
    pid_t child;
    unsigned pending, retired, first_kind;
    int release, pidfd, signal_number;
    int actual_status;
    uint64_t user_us, system_us;
};
static struct observations state;

pid_t __wrap_wait4(pid_t pid, int *status, int options, struct rusage *usage) {
    assert(pid > 0 && pid == state.child && status != NULL && usage != NULL);
    assert(options == WNOHANG || options == 0);
    pid_t got = __real_wait4(pid, status, options, usage);
    int saved = errno;
    uint64_t wire_got = got >= 0 ? (uint64_t)got : (uint64_t)(-(int64_t)saved);
    uint64_t kind = wait4_kind((uint64_t)pid, wire_got, got == pid ? (uint64_t)*status : 0);
    if (!got) {
        assert(kind == 0 && options == WNOHANG && state.retired == 0);
        if (!state.pending) {
            state.first_kind = (unsigned)kind;
            if (state.signal_number)
                assert(syscall(SYS_pidfd_send_signal, state.pidfd, state.signal_number, NULL, 0) == 0);
            /* Close only the test release pipe. The original owns its named
             * child, pidfd poll, timing, and final wait throughout. */
            assert(close(state.release) == 0);
            state.release = -1;
        }
        state.pending++;
    } else if (got == pid) {
        assert(kind == 1 && (WIFEXITED(*status) || WIFSIGNALED(*status)) && !state.retired);
        state.retired = 1;  /* ownership observed before conversion */
        state.actual_status = *status;
        state.user_us = wait4_time_us((uint64_t)usage->ru_utime.tv_sec, (uint64_t)usage->ru_utime.tv_usec);
        state.system_us = wait4_time_us((uint64_t)usage->ru_stime.tv_sec, (uint64_t)usage->ru_stime.tv_usec);
    } else {
        assert(got == -1 && kind == 2);
    }
    errno = saved;
    return got;
}

static void observation(const char *label, int exit_code, int signal_number) {
    state = (struct observations){0};
    int channel[2];
    assert(pipe2(channel, O_CLOEXEC) == 0);
    pid_t parent = getpid();
    pid_t child = fork();
    assert(child >= 0);
    if (!child) {
        /* Diagnostic cancellation must not leave an owned child running
         * after its original wait owner disappears. */
        if (prctl(PR_SET_PDEATHSIG, SIGKILL) != 0 || getppid() != parent) _exit(125);
        if (close(channel[1]) != 0) _exit(125);
        char byte;
        ssize_t amount;
        do { amount = read(channel[0], &byte, 1); } while (amount == -1 && errno == EINTR);
        if (amount != 0 || close(channel[0]) != 0) _exit(125);
        volatile uint64_t x = 19;
        for (uint64_t i = 0; i < 2000000; ++i) x = x * 1664525U + i + 1013904223U;
        _exit(exit_code);
    }
    assert(close(channel[0]) == 0);
    int pidfd = (int)syscall(SYS_pidfd_open, child, 0);
    assert(pidfd >= 0);
    state.child = child;
    state.release = channel[1];
    state.pidfd = pidfd;
    state.signal_number = signal_number;
    uint64_t original[8] = {0};
    uint64_t now = trnm_now_ns();
    assert(now && now <= UINT64_MAX - 2000000000);
    int original_error = trnm_controller_wait4(child, pidfd, now + 2000000000, original);
    assert(original_error == 0 && state.pending >= 1 && state.retired == 1);
    assert(state.first_kind == 0 && state.release == -1);
    assert(original[3] == 1 && original[4] == (uint64_t)state.actual_status
           && original[5] == state.user_us && original[6] == state.system_us && original[7] == 0);
    assert(state.user_us != UINT64_MAX && state.system_us != UINT64_MAX);
    if (signal_number) {
        assert(WIFSIGNALED(state.actual_status) && WTERMSIG(state.actual_status) == signal_number);
    } else {
        assert(WIFEXITED(state.actual_status) && WEXITSTATUS(state.actual_status) == exit_code);
        assert(state.user_us || state.system_us);
    }
    struct rusage usage;
    int status = 0;
    errno = 0;
    pid_t again = __real_wait4(child, &status, WNOHANG, &usage);
    int err = errno;
    assert(again == -1 && err == ECHILD);
    uint64_t again_kind = wait4_kind((uint64_t)child, (uint64_t)(-(int64_t)err), 0);
    assert(again_kind == 2);
    /* Retain exact copy of original and HIA results, never an aggregate or
     * max-RSS fact. PID is public ephemeral diagnostic metadata. */
    printf("%s %ld %u %u %d %" PRIu64 " %" PRIu64 " %" PRIu64 " %" PRIu64 " %d\n",
           label, (long)child, state.pending, state.retired, state.actual_status,
           state.user_us, state.system_us, original[5], original[6], err);
    assert(close(pidfd) == 0);
}

int main(void) {
    observation("exit-zero", 0, 0);
    observation("exit-seven", 7, 0);
    observation("exit-255", 255, 0);
    observation("sigterm", 0, SIGTERM);
    observation("sigkill", 0, SIGKILL);
    struct rusage usage;
    int status;
    pid_t self = getpid();
    errno = 0;
    assert(__real_wait4(self, &status, WNOHANG, &usage) == -1 && errno == ECHILD);
    assert(wait4_kind((uint64_t)self, (uint64_t)(-(int64_t)ECHILD), 0) == 2);
    puts("nonchild ECHILD");
    return 0;
}
