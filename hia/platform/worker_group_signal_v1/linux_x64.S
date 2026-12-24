.text
.p2align 4
.globl trnm_worker_group_kill_once_v1
.type trnm_worker_group_kill_once_v1,@function
trnm_worker_group_kill_once_v1:
    movl %esi, %esi
    movl $62, %eax
    syscall
    ret
.size trnm_worker_group_kill_once_v1, .-trnm_worker_group_kill_once_v1
.section .note.GNU-stack,"",@progbits
