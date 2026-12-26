#if !defined(__linux__) || !defined(__aarch64__)
#error Linux AArch64 syscall transport required
#endif
.text
.p2align 2
.global trnm_worker_waitid_once_v1
.type trnm_worker_waitid_once_v1,%function
trnm_worker_waitid_once_v1:
    mov w0, w0
    mov w1, w1
    mov w3, w3
    mov x4, xzr
    mov x8, #95
    svc #0
    ret
.size trnm_worker_waitid_once_v1,.-trnm_worker_waitid_once_v1
.section .note.GNU-stack,"",%progbits
