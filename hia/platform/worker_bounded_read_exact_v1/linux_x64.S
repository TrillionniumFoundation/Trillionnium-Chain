/* One Linux x86-64 read. No loop, retry, limit, ownership or errno policy. */
.text
.globl trnm_worker_bounded_read_exact_once_v1
.type trnm_worker_bounded_read_exact_once_v1,@function
trnm_worker_bounded_read_exact_once_v1:
    movslq %edi, %rdi
    xorl %eax, %eax
    syscall
    ret
.size trnm_worker_bounded_read_exact_once_v1,.-trnm_worker_bounded_read_exact_once_v1
.section .note.GNU-stack,"",@progbits
