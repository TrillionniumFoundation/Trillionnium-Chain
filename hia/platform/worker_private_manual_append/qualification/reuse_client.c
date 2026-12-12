#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "caller_common.h"
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

static int write_owned(const char *path, const char *bytes, mode_t mode) {
    int fd = open(path, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0600);
    if (fd < 0) return 0;
    size_t count = strlen(bytes);
    if (write(fd, bytes, count) != (ssize_t)count || fchmod(fd, mode) != 0) { close(fd); return 0; }
    return close(fd) == 0;
}
static int call(struct loaded_owner *owner, const unsigned char *path, size_t path_bytes,
                const char *line, uint64_t expected) {
    trnm_worker_private_manual_result_v1 result;
    char message[4096]; uint64_t status;
    if (!invoke_owner(owner, path, path_bytes, (const unsigned char *)line, strlen(line),
                      &status, &result, message, sizeof(message)) || status != expected) return 0;
    if (owner->native != NULL && result.stage > 3 && result.local_mutex_released != 1) return 0;
    return printf("%" PRIu64 " %zu %s\n", status, strlen(message), message) > 0;
}
#define CALL(path,line,status) do { if (!call(&owner,(const unsigned char *)(path),strlen(path),line,status)) return __LINE__; } while(0)
int main(int argc, char **argv) {
    if (argc != 4 || chdir(argv[3]) != 0) return 1;
    struct loaded_owner owner;
    if (!load_owner(argv[1], argv[2], &owner)) return 2;
    CALL("./bad", "bad\r", (UINT64_C(3) << 32) | 1);
    CALL("./good", "abc", 0);
    CALL("./good", "", 0);
    if (!write_owned("./incomplete", "old", 0600)) return 3;
    CALL("./incomplete", "new", (UINT64_C(3) << 32) | 5);
    if (!write_owned("./incomplete", "old\n", 0600)) return 4;
    CALL("./incomplete", "new", 0);
    if (!write_owned("./privacy", "old\n", 0640)) return 5;
    CALL("./privacy", "new", (UINT64_C(3) << 32) | 2);
    if (chmod("./privacy", 0600) != 0) return 6;
    CALL("./privacy", "new", 0);
    int fd = open("./capacity", O_CREAT | O_RDWR | O_CLOEXEC, 0600);
    if (fd < 0 || ftruncate(fd, 67108864) != 0 || close(fd) != 0) return 7;
    CALL("./capacity", "", (UINT64_C(3) << 32) | 4);
    if (!write_owned("./capacity", "", 0600)) return 8;
    CALL("./capacity", "small", 0);
    if (symlink("good", "./link") != 0) return 9;
    CALL("./link", "new", (UINT64_C(2) << 32) | ELOOP);
    if (unlink("./link") != 0) return 10;
    CALL("./link", "new", 0);
    const unsigned char nul_path[] = {'.','/','n','e','w','-','p','a','r','e','n','t','/','a',0,'x'};
    if (!call(&owner,nul_path,sizeof(nul_path),"new",(UINT64_C(2) << 32) | EINVAL)) return 11;
    CALL("./new-parent/good", "after nul", 0);
    if (fflush(stdout) != 0 || dlclose(owner.library) != 0) return 12;
    return 0;
}
