/* Qualification-only ordinary errno controls in a fresh observer process.
 * No ptrace, external target or privilege grant. The filter only removes this
 * process's ability to perform its selected flock/statx syscall; all other
 * syscalls retain their actual kernel results. The clock fixture is unchanged.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <stddef.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
#include <unistd.h>

int trnm_continuation_fixture_errno(int mode) {
    if (mode != 1 && mode != 2) { errno = EINVAL; return -1; }
    struct sock_filter flock_code[] = {
        BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, nr)),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, SYS_flock, 0, 1),
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ERRNO | EIO),
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW),
    };
    /* File::metadata uses AT_EMPTY_PATH. Path metadata used by mkdir and by
     * read-only observers retains its real kernel result. */
    struct sock_filter statx_code[] = {
        BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, nr)),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, SYS_statx, 0, 3),
        BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, args[2])),
        BPF_JUMP(BPF_JMP | BPF_JSET | BPF_K, 0x1000, 0, 1),
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ERRNO | EIO),
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW),
    };
    struct sock_fprog program = mode == 1
        ? (struct sock_fprog){ (unsigned short)(sizeof(flock_code)/sizeof(flock_code[0])), flock_code }
        : (struct sock_fprog){ (unsigned short)(sizeof(statx_code)/sizeof(statx_code[0])), statx_code };
    if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)) return -1;
    return prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, &program);
}
