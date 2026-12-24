#if !defined(__linux__) || !defined(__aarch64__)
#error Native Linux AArch64 syscall transport required
#endif
.text
.p2align 2
.global trnm_worker_pipe_read_once_v1
.type trnm_worker_pipe_read_once_v1,%function
trnm_worker_pipe_read_once_v1:
    sxtw x0, w0
    mov x8, #63
    svc #0
    ret
.size trnm_worker_pipe_read_once_v1,.-trnm_worker_pipe_read_once_v1

.p2align 2
.global trnm_worker_pipe_fcntl_once_v1
.type trnm_worker_pipe_fcntl_once_v1,%function
trnm_worker_pipe_fcntl_once_v1:
    sxtw x0, w0
    mov x8, #25
    svc #0
    ret
.size trnm_worker_pipe_fcntl_once_v1,.-trnm_worker_pipe_fcntl_once_v1
.section .note.GNU-stack,"",%progbits
