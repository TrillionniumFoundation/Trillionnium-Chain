.text
.globl trnm_tcp_frame_timeout_once_v1
.type trnm_tcp_frame_timeout_once_v1,@function
trnm_tcp_frame_timeout_once_v1:
    movq %rdx,-16(%rsp)
    movq %rcx,-8(%rsp)
    movq %rsi,%rdx
    movl $1,%esi
    leaq -16(%rsp),%r10
    movl $16,%r8d
    movl $54,%eax
    syscall
    ret
.size trnm_tcp_frame_timeout_once_v1,.-trnm_tcp_frame_timeout_once_v1
.globl trnm_tcp_frame_recv_once_v1
.type trnm_tcp_frame_recv_once_v1,@function
trnm_tcp_frame_recv_once_v1:
    xorl %r10d,%r10d
    xorl %r8d,%r8d
    xorl %r9d,%r9d
    movl $45,%eax
    syscall
    ret
.size trnm_tcp_frame_recv_once_v1,.-trnm_tcp_frame_recv_once_v1
.globl trnm_tcp_frame_send_once_v1
.type trnm_tcp_frame_send_once_v1,@function
trnm_tcp_frame_send_once_v1:
    movl $16384,%r10d
    xorl %r8d,%r8d
    xorl %r9d,%r9d
    movl $44,%eax
    syscall
    ret
.size trnm_tcp_frame_send_once_v1,.-trnm_tcp_frame_send_once_v1
.section .note.GNU-stack,"",@progbits
