.text
.p2align 4
.globl trnm_worker_pidfd_open_once_v1
.type trnm_worker_pidfd_open_once_v1,@function
trnm_worker_pidfd_open_once_v1:
    movl %edi, %edi
    movl %esi, %esi
    movl $434, %eax
    syscall
    ret
.size trnm_worker_pidfd_open_once_v1,.-trnm_worker_pidfd_open_once_v1
.section .note.GNU-stack,"",@progbits
