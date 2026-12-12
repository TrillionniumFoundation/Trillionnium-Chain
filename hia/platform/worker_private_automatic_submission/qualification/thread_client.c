#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "caller_common.h"
#include <pthread.h>
#include <sys/syscall.h>
#include <unistd.h>

struct task { struct automatic_owner *owner; const char *path; const char *line;
    int number; int automatic; uint64_t status; int okay; };
static void *run(void *opaque) {
    struct task *task = (struct task *)opaque;
    printf("thread %d %ld\n", task->number, syscall(SYS_gettid)); fflush(stdout);
    char message[4096];
    trnm_clock_fixture_set(1, 1700000000, 123456789, EIO);
    if (task->automatic) {
        unsigned char request[182], result[320];
        memcpy(request, "WARPQ001", 8); auto_put(request, 8, 7); auto_put(request, 16, 6);
        auto_put(request, 24, 64); auto_put(request, 32, 64); auto_put(request, 40, 0);
        memcpy(request + 48, "worker", 6);
        for (size_t i = 0; i < 32; ++i) { memcpy(request + 54 + i * 2, "ab", 2); memcpy(request + 118 + i * 2, "12", 2); }
        task->okay = invoke_automatic(task->owner, (const unsigned char *)task->path, strlen(task->path),
            request, sizeof(request), &task->status, result, message, sizeof(message));
        if (task->status == 0 && (memcmp(result + 128, request + 118, 64) != 0 || trnm_clock_fixture_calls() != 1))
            task->okay = 0;
    } else {
        trnm_worker_private_manual_result_v1 result;
        task->okay = invoke_owner(&task->owner->manual, (const unsigned char *)task->path, strlen(task->path),
            (const unsigned char *)task->line, strlen(task->line), &task->status, &result, message, sizeof(message));
        if (trnm_clock_fixture_calls() != 0) task->okay = 0;
    }
    return NULL;
}
int main(int argc, char **argv) {
    if (argc != 5 || chdir(argv[3]) != 0) return 1;
    struct automatic_owner owner;
    if (!load_automatic(argv[1], argv[2], &owner)) return 2;
    int first_automatic = atoi(argv[4]);
    if (first_automatic != 0 && first_automatic != 1) return 3;
    struct task first = {&owner, "./first.log", "first-owned-thread", 1, first_automatic, 0, 0};
    struct task second = {&owner, "./second-parent/journal", "second-owned-thread", 2, !first_automatic, 0, 0};
    pthread_t thread1, thread2;
    if (pthread_create(&thread1, NULL, run, &first) != 0) return 4;
    char command;
    if (read(0, &command, 1) != 1 || command != 'B') return 5;
    if (pthread_create(&thread2, NULL, run, &second) != 0) return 6;
    if (pthread_join(thread1, NULL) != 0 || pthread_join(thread2, NULL) != 0) return 7;
    printf("done %d %" PRIu64 " %d %" PRIu64 "\n", first.okay, first.status, second.okay, second.status);
    if (fflush(stdout) != 0 || dlclose(owner.manual.library) != 0) return 8;
    return first.okay && second.okay && first.status == 0 && second.status == 0 ? 0 : 9;
}
