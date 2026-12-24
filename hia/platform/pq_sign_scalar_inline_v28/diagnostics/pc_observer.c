#define _GNU_SOURCE
#include <errno.h>
#include <signal.h>
#include <stdint.h>
#include <sys/time.h>
#include <ucontext.h>

/* Diagnostic-only interrupted-PC observation. No crypto or native-image edits. */
#if !defined(__x86_64__)
#error This observer records the actual Linux x86_64 interrupted RIP.
#endif
#define CAPACITY 65536
static uint64_t pcs[CAPACITY];
static volatile sig_atomic_t count;
static volatile sig_atomic_t dropped;
static int installed;
static struct sigaction previous;

static void observe(int number, siginfo_t *information, void *context) {
    (void)number;
    (void)information;
    sig_atomic_t at = count;
    if (at < CAPACITY) {
        pcs[at] = (uint64_t)((ucontext_t *)context)->uc_mcontext.gregs[REG_RIP];
        count = at + 1;
    } else {
        dropped = 1;
    }
}

int v28_sample_begin(unsigned microseconds) {
    sigset_t blocked, saved;
    struct itimerval prior_timer, timer = {{0, 0}, {0, 0}};
    struct sigaction action = {0};
    if (installed || microseconds < 100 || microseconds > 10000) return EINVAL;
    if (getitimer(ITIMER_PROF, &prior_timer)) return errno;
    if (prior_timer.it_value.tv_sec || prior_timer.it_value.tv_usec ||
        prior_timer.it_interval.tv_sec || prior_timer.it_interval.tv_usec) return EBUSY;
    if (sigaction(SIGPROF, 0, &previous)) return errno;
    if (previous.sa_handler != SIG_DFL && previous.sa_handler != SIG_IGN) return EBUSY;
    sigemptyset(&blocked);
    sigaddset(&blocked, SIGPROF);
    if (sigprocmask(SIG_BLOCK, &blocked, &saved)) return errno;
    if (sigismember(&saved, SIGPROF)) {
        sigprocmask(SIG_SETMASK, &saved, 0);
        return EBUSY;
    }
    count = 0;
    dropped = 0;
    sigemptyset(&action.sa_mask);
    action.sa_sigaction = observe;
    action.sa_flags = SA_SIGINFO;
    if (sigaction(SIGPROF, &action, 0)) {
        int failure = errno;
        sigprocmask(SIG_SETMASK, &saved, 0);
        return failure;
    }
    timer.it_value.tv_usec = microseconds;
    timer.it_interval.tv_usec = microseconds;
    if (setitimer(ITIMER_PROF, &timer, 0)) {
        int failure = errno;
        sigaction(SIGPROF, &previous, 0);
        sigprocmask(SIG_SETMASK, &saved, 0);
        return failure;
    }
    installed = 1;
    if (sigprocmask(SIG_SETMASK, &saved, 0)) return errno;
    return 0;
}

int v28_sample_end(void) {
    sigset_t blocked, saved;
    struct itimerval disabled = {{0, 0}, {0, 0}};
    struct timespec immediate = {0, 0};
    int failure = 0;
    if (!installed) return EINVAL;
    sigemptyset(&blocked);
    sigaddset(&blocked, SIGPROF);
    if (sigprocmask(SIG_BLOCK, &blocked, &saved)) return errno;
    if (setitimer(ITIMER_PROF, &disabled, 0)) failure = errno;
    /* Consume this observer's pending timer signal before restoring it. */
    while (sigtimedwait(&blocked, 0, &immediate) == SIGPROF) {}
    if (sigaction(SIGPROF, &previous, 0) && !failure) failure = errno;
    installed = 0;
    if (sigprocmask(SIG_SETMASK, &saved, 0) && !failure) failure = errno;
    return failure;
}

uint64_t v28_sample_count(void) { return (uint64_t)count; }
uint64_t v28_sample_at(uint64_t index) { return index < (uint64_t)count ? pcs[index] : 0; }
uint64_t v28_sample_dropped(void) { return (uint64_t)dropped; }
