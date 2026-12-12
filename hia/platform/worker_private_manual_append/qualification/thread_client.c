#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "caller_common.h"
#include <pthread.h>
#include <sys/syscall.h>
#include <unistd.h>

struct task { struct loaded_owner *owner; const char *path; const char *line; int number; uint64_t status; int okay; };
static void *run(void *opaque) {
    struct task *task = (struct task *)opaque;
    printf("thread %d %ld\n", task->number, syscall(SYS_gettid)); fflush(stdout);
    trnm_worker_private_manual_result_v1 result;
    char message[4096];
    task->okay = invoke_owner(task->owner, (const unsigned char *)task->path, strlen(task->path),
        (const unsigned char *)task->line, strlen(task->line), &task->status, &result, message, sizeof(message));
    return NULL;
}
int main(int argc, char **argv) {
    if (argc != 4 || chdir(argv[3]) != 0) return 1;
    struct loaded_owner owner;
    if (!load_owner(argv[1], argv[2], &owner)) return 2;
    struct task first = {&owner, "./first.log", "first-owned-thread", 1, 0, 0};
    struct task second = {&owner, "./second-parent/journal", "second-owned-thread", 2, 0, 0};
    pthread_t thread1, thread2;
    if (pthread_create(&thread1, NULL, run, &first) != 0) return 3;
    char command;
    if (read(0, &command, 1) != 1 || command != 'B') return 4;
    if (pthread_create(&thread2, NULL, run, &second) != 0) return 5;
    if (pthread_join(thread1, NULL) != 0 || pthread_join(thread2, NULL) != 0) return 6;
    printf("done %d %" PRIu64 " %d %" PRIu64 "\n", first.okay, first.status, second.okay, second.status);
    if (fflush(stdout) != 0 || dlclose(owner.library) != 0) return 7;
    return first.okay && second.okay && first.status == 0 && second.status == 0 ? 0 : 8;
}
