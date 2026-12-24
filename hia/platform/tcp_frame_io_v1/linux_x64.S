.text
.globl tf_timeout_raw
.type tf_timeout_raw,@function
tf_timeout_raw:
    movq %rdx,-16(%rsp)
    movq %rcx,-8(%rsp)
    movq %rsi,%rdx
    movl $1,%esi
    leaq -16(%rsp),%r10
    movl $16,%r8d
    movl $54,%eax
    syscall
    ret
.size tf_timeout_raw,.-tf_timeout_raw
.globl tf_recv_raw
.type tf_recv_raw,@function
tf_recv_raw:
    xorl %r10d,%r10d
    xorl %r8d,%r8d
    xorl %r9d,%r9d
    movl $45,%eax
    syscall
    ret
.size tf_recv_raw,.-tf_recv_raw
.globl tf_send_raw
.type tf_send_raw,@function
tf_send_raw:
    movl $16384,%r10d
    xorl %r8d,%r8d
    xorl %r9d,%r9d
    movl $44,%eax
    syscall
    ret
.size tf_send_raw,.-tf_send_raw
.section .note.GNU-stack,"",@progbits
