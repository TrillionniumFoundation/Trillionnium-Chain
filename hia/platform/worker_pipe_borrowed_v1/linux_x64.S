/* Single Linux x86-64 syscalls only; all decisions are in step.hepta. */
.text
.globl trnm_worker_pipe_read_once_v1
.type trnm_worker_pipe_read_once_v1,@function
trnm_worker_pipe_read_once_v1:
    movslq %edi, %rdi
    xorl %eax, %eax
    syscall
    ret
.size trnm_worker_pipe_read_once_v1,.-trnm_worker_pipe_read_once_v1

.globl trnm_worker_pipe_fcntl_once_v1
.type trnm_worker_pipe_fcntl_once_v1,@function
trnm_worker_pipe_fcntl_once_v1:
    movslq %edi, %rdi
    movl $72, %eax
    syscall
    ret
.size trnm_worker_pipe_fcntl_once_v1,.-trnm_worker_pipe_fcntl_once_v1
.section .note.GNU-stack,"",@progbits
