/* One Linux x86-64 waitid syscall; policy and result decoding are HIA. */
.text
.globl trnm_worker_waitid_once_v1
.type trnm_worker_waitid_once_v1,@function
trnm_worker_waitid_once_v1:
    movl %edi, %edi
    movl %esi, %esi
    movl %ecx, %r10d
    xorl %r8d, %r8d
    movl $247, %eax
    syscall
    ret
.size trnm_worker_waitid_once_v1,.-trnm_worker_waitid_once_v1
.section .note.GNU-stack,"",@progbits
